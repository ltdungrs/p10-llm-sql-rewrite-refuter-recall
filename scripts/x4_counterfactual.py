# X4 addendum A2 (2026-12-01): counterfactual runs for the 11 pairs re-read in X4-A1. DIAGNOSTIC; no refuter or prover is re-run.
# For each pair and each confirming counterexample instance: run q1 and q2 unedited (must reproduce a difference), then apply ONE edit that
# removes the claimed mechanism and run again. Expected if the read cause is right: the multisets become equal.
# Run in WSL: nice -n 19 python3 scripts/x4_counterfactual.py <out json>   (cwd = e1)
import json, os, sys, copy, collections
from decimal import Decimal
E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(E1, 'tools', 'replay')); sys.path.insert(0, os.path.join(E1, 'tools', 'common'))
import replay_pg as R
import e1common as C
OUT = sys.argv[1]
pairs = {p['pair_id']: p for p in C.load_pairs(os.path.join(E1, 'data/rc_all_pairs.jsonl'))}
ddl_text = C.read_ddl(); ddl_tables = C.parse_ddl(ddl_text)
conn = C.pg_connect()
res = {}
for tool in ('lasso', 'sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3'):
    res[tool] = {}
    for pop in ('hstar', 'rc_rest'):
        f = os.path.join(E1, 'runs/%s/%s.jsonl' % (pop, tool))
        if os.path.exists(f):
            for l in open(f, encoding='utf-8'):
                r = json.loads(l)
                if r['verdict'] == 'NEQ':
                    res[tool][r['pair_id']] = r


def run(cex, q):
    schema = 'x4cf_%d' % os.getpid()
    C.fresh_schema(conn, schema, ddl_text)
    cur = conn.cursor(); cur.execute('SET search_path TO "%s"' % schema)
    R.insert_rows(cur, cex, ddl_tables); conn.commit()
    try:
        cur.execute('SET search_path TO "%s"' % schema); cur.execute('SET statement_timeout = 30000')
        cur.execute(q.strip().rstrip(';')); rows = cur.fetchall(); conn.commit()
    except Exception as e:
        conn.rollback(); rows = 'ERR ' + C.short(e, 200)
    cur.close(); C.drop_schema(conn, schema)
    return rows


def norm(v): return Decimal(str(v)).normalize() if isinstance(v, (Decimal, float)) else (v.strip() if isinstance(v, str) else v)
def cmp(a, b):
    if isinstance(a, str) or isinstance(b, str): return dict(error=[a if isinstance(a, str) else None, b if isinstance(b, str) else None])
    ta = [tuple(norm(v) for v in r) for r in a]; tb = [tuple(norm(v) for v in r) for r in b]
    return dict(n1=len(a), n2=len(b), multiset_equal=collections.Counter(ta) == collections.Counter(tb))


def set_where(tab, col, pred, val):
    def f(cex):
        c = copy.deepcopy(cex); n = 0
        for row in c.get(tab, []):
            if pred(row): row[col] = val; n += 1
        return c, n
    return f


def datesk(cex):
    c = copy.deepcopy(cex); rows = c['date_dim']
    ins = [r['d_date_sk'] for r in rows if r.get('d_date') and '1999-02-22' <= r['d_date'] <= '1999-03-24']
    lo, hi = min(ins), max(ins); keep = []; n = 0
    for r in rows:
        if lo <= r['d_date_sk'] <= hi and not (r.get('d_date') and '1999-02-22' <= r['d_date'] <= '1999-03-24'): n += 1
        else: keep.append(r)
    c['date_dim'] = keep
    return c, n


def dangling(cex):
    c = copy.deepcopy(cex); ks = {r['d_date_sk'] for r in c['date_dim']}; n = 0
    for r in c['catalog_sales']:
        if r.get('cs_sold_date_sk') is not None and r['cs_sold_date_sk'] not in ks: r['cs_sold_date_sk'] = None; n += 1
    return c, n


def both(cex):
    c, n1 = datesk(cex); c, n2 = dangling(c)
    return c, n1 + n2


moy = set_where('date_dim', 'd_moy', lambda r: r.get('d_moy') is None or not (1 <= r['d_moy'] <= 12), 6)
nk = lambda t, c, v: set_where(t, c, lambda r: r.get(c) is None, v)
PLAN = {
    'c18937b4ba68': ('dropped_moy', 'instance', moy), 'c4edbc91e566': ('dropped_moy', 'instance', moy), 'ede24adaeb92': ('dropped_moy', 'instance', moy),
    '5f45d908c846': ('datesk_range', 'instance', datesk), '5f45d908c846#b': ('dangling_date_sk', 'instance', dangling), '5f45d908c846#c': ('datesk_and_dangling', 'instance', both),
    '60eacdde4cb8': ('null_key', 'instance', nk('item', 'i_category', 'cat_x')), 'da51949c2581': ('null_key', 'instance', nk('item', 'i_category', 'cat_x')),
    'd28107506a81': ('null_key', 'instance', nk('item', 'i_category', 'cat_x')), '6b8908f5aca1': ('null_key', 'instance', nk('call_center', 'cc_name', 'cc_x')),
    'b3a2e0dbd099': ('null_key', 'instance', nk('item', 'i_brand_id', 7)),
    '117c9a13fd29': ('boundary_rows', 'q2', None), '810c6355a1f1': ('cast_char5', 'q2', None),
}
report = []
for pid, (cat, kind, fn) in PLAN.items():
    pid0 = pid; pid = pid.split('#')[0]
    p = pairs[pid]
    for tool in ('lasso', 'sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3'):
        if pid not in res[tool]: continue
        cex = res[tool][pid]['counterexample']['tables']
        if tool.startswith('sqlwitness'): cex = R.repair_tables(cex, ddl_tables)
        e = dict(pair_id=pid, tool=tool, category=cat, edit=kind)
        e['unedited'] = cmp(run(cex, p['q1']), run(cex, p['q2']))
        if kind == 'instance':
            cex2, n = fn(cex); e['rows_edited'] = n
            e['edited'] = cmp(run(cex2, p['q1']), run(cex2, p['q2']))
        elif cat == 'boundary_rows':
            q2 = 'SELECT * FROM (' + p['q2'].strip().rstrip(';') + ') t WHERE psum IS NOT NULL AND nsum IS NOT NULL'
            e['edited'] = cmp(run(cex, p['q1']), run(cex, q2))
        else:
            old = 'CAST("item0"."i_size0" AS CHAR(5))'
            assert old in p['q2']
            e['rows_edited'] = p['q2'].count(old)
            e['edited'] = cmp(run(cex, p['q1']), run(cex, p['q2'].replace(old, '"item0"."i_size0"')))
        report.append(e); print(json.dumps(e))
json.dump(report, open(OUT, 'w', encoding='utf-8'), indent=1)
