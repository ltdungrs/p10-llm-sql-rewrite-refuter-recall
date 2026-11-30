# Replays every refuter NEQ counterexample on PostgreSQL 16 (true DDL, then widened DDL as diagnostic), via WSL.
# Usage: python -I replay_all.py pop1,pop2
import os, subprocess, sys, json

E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WE1 = '/mnt/d/CODE/odoo-ltdungrs/specs_learning/p10_sql_equivalence_checking_z3/e1'
SRC = {'neq_calib': 'data/unsafe_neq_calib.jsonl', 'hstar': 'data/hstar_pairs.jsonl', 'eq_calib': 'data/eq_calib_pairs.jsonl',
       'rc_rest': 'data/rc_rest_pairs.jsonl'}
REF = ['sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3', 'lasso']
for pop in sys.argv[1].split(','):
    for t in REF:
        res = os.path.join(E1, 'runs', pop, t + '.jsonl')
        if not os.path.exists(res):
            continue
        n = sum(1 for l in open(res, encoding='utf-8') if l.strip() and json.loads(l)['verdict'] == 'NEQ')
        for mode, suf in (('true', '_replay'), ('repaired', '_replay_repaired'), ('widened', '_replay_widened')):
            out = '%s/runs/%s/%s%s.jsonl' % (WE1, pop, t, suf)
            cmd = 'cd %s && service postgresql start >/dev/null 2>&1; python3 tools/replay/replay_pg.py --pairs %s --results runs/%s/%s.jsonl --out %s --ddl-mode %s' % (
                WE1, SRC[pop], pop, t, out, mode)
            r = subprocess.run(['wsl', '-d', 'Ubuntu-24.04', '--', 'bash', '-lc', cmd], capture_output=True, text=True, timeout=1500,
                               env=dict(os.environ, MSYS_NO_PATHCONV='1'))
            print(pop, t, mode, 'neq', n, 'rc', r.returncode, (r.stdout + r.stderr)[-200:].replace('\n', ' | '), flush=True)
