import json, os, sys, glob, hashlib
D = sys.argv[1]; OUT = sys.argv[2]
out = []
L = [l.rstrip('\n') for l in open(os.path.join(D, 'sqlsolver_benchmarks/data/rules.tpcds.calcite.txt'), encoding='utf-8') if l.strip()]
for i in range(0, len(L) - 1, 2):
    out.append(dict(pair_id='sqs_tpcds_%03d' % (i // 2 + 1), population='EQ_calib_sqlsolver_tpcds', database='tpcds', q1=L[i], q2=L[i + 1]))
for d in sorted(glob.glob(os.path.join(D, 'logos_core/data/rbot/dsb/query*'))):
    n = os.path.basename(d); a = os.path.join(d, n + '_0.sql'); b = os.path.join(d, n + '_1.sql')
    if os.path.exists(a) and os.path.exists(b):
        out.append(dict(pair_id='logos_dsb_' + n, population='EQ_calib_logos_rbot_dsb', database='dsb', q1=open(a, encoding='utf-8').read().strip(), q2=open(b, encoding='utf-8').read().strip()))
with open(os.path.join(OUT, 'eq_calib_pairs.jsonl'), 'w', encoding='utf-8', newline='\n') as f:
    for r in out: f.write(json.dumps(r, ensure_ascii=False) + '\n')
import collections; print('EQ-calib', len(out), collections.Counter(r['population'] for r in out))
