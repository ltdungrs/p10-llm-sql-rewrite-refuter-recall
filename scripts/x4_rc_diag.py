# X4 (DIAGNOSTIC, see DEVIATION_X4_2026-11-30.md): per-pair evidence for the 18 RC-all REFUTED pairs. Derived from r2_eq_diag.py.
# Run in WSL: nice -n 19 python3 scripts/x4_rc_diag.py <out json>   (cwd = e1)
import json, os, sys, re, collections
from decimal import Decimal

E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(E1, 'tools', 'replay')); sys.path.insert(0, os.path.join(E1, 'tools', 'common'))
import replay_pg as R
import e1common as C

OUT = sys.argv[1]
pairs = {p['pair_id']: p for p in C.load_pairs(os.path.join(E1, 'data/rc_all_pairs.jsonl'))}
HS = {json.loads(l)['pair_id'] for l in open(os.path.join(E1, 'data/hstar_pairs.jsonl'), encoding='utf-8') if l.strip()}
cls = [json.loads(l) for l in open(os.path.join(E1, 'analysis/classified_rc_all.jsonl'), encoding='utf-8')]
ids = [c['pair_id'] for c in cls if c['state'] == 'REFUTED']
assert len(ids) == 18, len(ids)
ddl_text = C.read_ddl(); ddl_tables = C.parse_ddl(ddl_text)


def load(tool):
    out = {}
    for pop in ('hstar', 'rc_rest'):
        f = os.path.join(E1, 'runs/%s/%s.jsonl' % (pop, tool))
        if not os.path.exists(f):
            continue
        for l in open(f, encoding='utf-8'):
            r = json.loads(l)
            if r['verdict'] == 'NEQ':
                out[r['pair_id']] = r
    return out


res = {t: load(t) for t in ('lasso', 'sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3')}
conn = C.pg_connect()


def raw(v):
    if isinstance(v, Decimal):
        return 'D:' + format(v, 'f')
    if isinstance(v, float):
        return 'F:' + repr(v)
    return None if v is None else ('S:' + str(v) if not isinstance(v, (int, bool)) else 'I:' + str(v))


def tol(v, places):
    if v is None:
        return None
    if isinstance(v, (Decimal, float)):
        return 'N:' + str(round(float(v), places))
    if isinstance(v, int) and not isinstance(v, bool):
        return 'N:' + str(float(v))
    return 'S:' + str(v).strip()


def run(schema, cex, q, rev):
    C.fresh_schema(conn, schema, ddl_text)
    cur = conn.cursor(); cur.execute('SET search_path TO "%s"' % schema)
    R.insert_rows(cur, cex, ddl_tables, reverse=rev); conn.commit()
    o = []
    for tag in q:
        try:
            cur.execute('SET search_path TO "%s"' % schema); cur.execute('SET statement_timeout = 30000')
            cur.execute(q[tag].strip().rstrip(';')); rows = cur.fetchall(); conn.commit(); o.append(rows)
        except Exception as e:
            conn.rollback(); o.append('ERR ' + C.short(e, 200))
    cur.close(); C.drop_schema(conn, schema)
    return o


report = []
for pid in ids:
    p = pairs[pid]
    for tool in ('lasso', 'sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3'):
        if pid not in res[tool]:
            continue
        cex = res[tool][pid]['counterexample']['tables']
        if tool.startswith('sqlwitness'):
            cex = R.repair_tables(cex, ddl_tables)
        schema = 'x4diag_%d' % os.getpid()
        entry = dict(pair_id=pid, tool=tool, ddl_mode='true' if tool == 'lasso' else 'repaired', in_hstar=pid in HS, limit1=bool(re.search(r'\blimit\s+\d+\s*;?\s*$', p['q1'].strip(), re.I)), limit2=bool(re.search(r'\blimit\s+\d+\s*;?\s*$', p['q2'].strip(), re.I)),
                     cex_rows={t: len(v) for t, v in cex.items()})
        try:
            a, b = run(schema, cex, {'q1': p['q1'], 'q2': p['q2']}, False)
            a2, b2 = run(schema, cex, {'q1': p['q1'], 'q2': p['q2']}, True)
        except Exception as e:
            entry['error'] = C.short(e, 300); report.append(entry); continue
        if isinstance(a, str) or isinstance(b, str):
            entry.update(q1_err=a if isinstance(a, str) else None, q2_err=b if isinstance(b, str) else None)
            report.append(entry); continue
        ra = [tuple(raw(v) for v in r) for r in a]; rb = [tuple(raw(v) for v in r) for r in b]
        entry.update(n1=len(a), n2=len(b), q1_rows=ra[:12], q2_rows=rb[:12],
                     exact_multiset=collections.Counter(ra) == collections.Counter(rb), exact_ordered=ra == rb)
        for pl in (2, 4, 6):
            ta = [tuple(tol(v, pl) for v in r) for r in a]; tb = [tuple(tol(v, pl) for v in r) for r in b]
            entry['tol%d_multiset' % pl] = collections.Counter(ta) == collections.Counter(tb)
        entry['rev_same_q1'] = (a2 == a) if not isinstance(a2, str) else None
        entry['rev_same_q2'] = (b2 == b) if not isinstance(b2, str) else None
        if len(a) == len(b):
            entry['cell_diffs'] = [[i, j, raw(x), raw(y)] for i, (r1, r2) in enumerate(zip(a, b)) for j, (x, y) in enumerate(zip(r1, r2)) if raw(x) != raw(y)][:12]
        report.append(entry)
json.dump(report, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
for e in report:
    print(e['pair_id'], e['tool'], {k: v for k, v in e.items() if k in ('n1', 'n2', 'exact_multiset', 'exact_ordered', 'tol2_multiset', 'tol4_multiset', 'tol6_multiset', 'q1_err', 'q2_err', 'error')})
