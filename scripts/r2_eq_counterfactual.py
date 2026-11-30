# R2 addendum R2-A1 (DIAGNOSTIC): counterfactual edits of q2 on the same confirmed counterexample instances.
# Run in WSL: nice -n 19 python3 scripts/r2_eq_counterfactual.py <out json>   (cwd = e1)
import json, os, sys, collections
from decimal import Decimal

E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(E1, 'tools', 'replay')); sys.path.insert(0, os.path.join(E1, 'tools', 'common'))
import replay_pg as R
import e1common as C

pairs = {p['pair_id']: p for p in C.load_pairs(os.path.join(E1, 'data/eq_calib_pairs.jsonl'))}
ddl_text = C.read_ddl(); ddl_tables = C.parse_ddl(ddl_text)
res = {}
for tool in ('lasso', 'sqlwitness'):
    res[tool] = {}
    for l in open(os.path.join(E1, 'runs/eq_calib/%s.jsonl' % tool), encoding='utf-8'):
        r = json.loads(l)
        if r['verdict'] == 'NEQ':
            res[tool][r['pair_id']] = r
conn = C.pg_connect()


def run(cex, q):
    schema = 'r2cf_%d' % os.getpid()
    C.fresh_schema(conn, schema, ddl_text)
    cur = conn.cursor(); cur.execute('SET search_path TO "%s"' % schema)
    R.insert_rows(cur, cex, ddl_tables); conn.commit()
    cur.execute('SET statement_timeout = 30000'); cur.execute(q.strip().rstrip(';')); rows = cur.fetchall(); conn.commit()
    cur.close(); C.drop_schema(conn, schema)
    return rows


def norm(v, nd=None):
    if isinstance(v, (Decimal, float)):
        return round(float(v), nd) if nd is not None else Decimal(str(v)).normalize()
    return v.strip() if isinstance(v, str) else v


def cmp(a, b, nd=None):
    ta = [tuple(norm(v, nd) for v in r) for r in a]; tb = [tuple(norm(v, nd) for v in r) for r in b]
    return dict(multiset=collections.Counter(ta) == collections.Counter(tb), ordered=ta == tb)


plan = [('C1', 'sqs_tpcds_025', None), ('C1', 'sqs_tpcds_056', None), ('C2', 'sqs_tpcds_040', ('AS CHAR)', 'AS VARCHAR)')),
        ('C2', 'logos_dsb_query084', ('AS CHAR)', 'AS VARCHAR)')), ('C3', 'sqs_tpcds_061', ('DECIMAL(19, 0)', 'DECIMAL(19, 2)')),
        ('C4', 'logos_dsb_query018', None)]
out = []
for cid, pid, edit in plan:
    p = pairs[pid]
    for tool in ('lasso', 'sqlwitness'):
        if pid not in res[tool]:
            continue
        cex = res[tool][pid]['counterexample']['tables']
        if tool == 'sqlwitness':
            cex = R.repair_tables(cex, ddl_tables)
        a = run(cex, p['q1']); q2 = p['q2']
        e = dict(case=cid, pair_id=pid, tool=tool)
        b0 = run(cex, q2)
        e['unedited'] = cmp(a, b0)
        if cid == 'C1':
            n = len(a[0]) if a else 5
            b = [r[:n] for r in b0]
            e['edit'] = 'q2 projected to first %d columns' % n; e['result'] = cmp(a, b)
        elif cid in ('C2', 'C3'):
            assert edit[0] in q2
            b = run(cex, q2.replace(edit[0], edit[1])); e['edit'] = '%s -> %s' % edit; e['result'] = cmp(a, b)
        else:
            e['edit'] = 'abs tolerance 0.01'
            diffs = [abs(float(x) - float(y)) for r1, r2 in zip(a, b0) for x, y in zip(r1, r2) if isinstance(x, Decimal) and isinstance(y, Decimal)]
            e['max_abs_cell_diff'] = max(diffs) if diffs else None
            e['result'] = cmp(a, b0, 2)
        out.append(e); print(json.dumps(e, default=str))
json.dump(out, open(sys.argv[1], 'w', encoding='utf-8'), indent=1, default=str)
