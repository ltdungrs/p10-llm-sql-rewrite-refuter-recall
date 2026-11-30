# Windows-side resumable driver: runs each (population, tool) in small chunks through WSL, one process at a time.
# Usage: python -I run_all.py [--only tool1,tool2] [--pops p1,p2] [--chunk 3]
# State is the per-tool result JSONL itself (append-only, --resume), so killing this driver loses at most one chunk.
import argparse, json, os, subprocess, sys, time, datetime

E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WE1 = '/mnt/d/CODE/odoo-ltdungrs/specs_learning/p10_sql_equivalence_checking_z3/e1'
POPS = {  # population -> (original-SQL file for refuters, normalized file for provers)
    'neq_calib': ('data/unsafe_neq_calib.jsonl', 'data/norm/unsafe_neq_calib.prover.jsonl'),
    'hstar': ('data/hstar_pairs.jsonl', 'data/norm/hstar_pairs.prover.jsonl'),
    'eq_calib': ('data/eq_calib_pairs.jsonl', 'data/norm/eq_calib_pairs.prover.jsonl'),
    'rc_rest': ('data/rc_rest_pairs.jsonl', 'data/norm/rc_rest_pairs.prover.jsonl'),
}
TOOLS = {  # tool -> (wrapper, uses normalized SQL)
    'qed': ('tools/qed/run_qed.py', True),
    'sqlsolver': ('tools/sqlsolver/run_sqlsolver.py', True),
    'sqlwitness': ('tools/sqlwitness/run_sqlwitness.py', False),
    'lasso': ('tools/lasso/run_lasso.py', False),
    'sqlwitness_r2': ('tools/sqlwitness/run_sqlwitness.py', False),
    'sqlwitness_r3': ('tools/sqlwitness/run_sqlwitness.py', False),
}
LOG = os.path.join(E1, 'runs', 'run_all.log')


def log(msg):
    line = '%s %s' % (datetime.datetime.now().isoformat(timespec='seconds'), msg)
    print(line, flush=True)
    with open(LOG, 'a', encoding='utf-8', newline='\n') as f:
        f.write(line + '\n')


def cleanup():
    # P10-only recovery before every chunk: kill leftover P10 tool processes (orphans from a timed-out chunk) and P10 PG sessions.
    # NEVER wsl --shutdown / wsl -t: other topics run in the same WSL VM.
    try:
        subprocess.run(['wsl', '-d', 'Ubuntu-24.04', '--', 'bash', WE1 + '/tools/common/p10_cleanup.sh'], capture_output=True, text=True,
                       timeout=90, env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    except subprocess.TimeoutExpired:
        log('cleanup timeout')


def ids(path):
    if not os.path.exists(path):
        return set()
    out = set()
    for l in open(path, encoding='utf-8'):
        try:
            out.add(json.loads(l)['pair_id'])
        except Exception:
            pass
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default=','.join(TOOLS))
    ap.add_argument('--pops', default=','.join(POPS))
    ap.add_argument('--chunk', type=int, default=3)
    ap.add_argument('--timeout', type=int, default=60)
    a = ap.parse_args()
    for pop in a.pops.split(','):
        for tool in a.only.split(','):
            if tool in ('sqlwitness_r2', 'sqlwitness_r3') and pop not in ('neq_calib', 'hstar'):
                continue  # prereg A1.4: repeated SQLWitness runs only on H* and NEQ-calib
            wrapper, normed = TOOLS[tool]
            src = POPS[pop][1 if normed else 0]
            if not os.path.exists(os.path.join(E1, wrapper)):
                log('SKIP %s/%s: wrapper missing' % (pop, tool)); continue
            pairs = [json.loads(l) for l in open(os.path.join(E1, src), encoding='utf-8') if l.strip()]
            os.makedirs(os.path.join(E1, 'runs', pop), exist_ok=True)
            out = os.path.join(E1, 'runs', pop, tool + '.jsonl')
            fails = 0
            while True:
                done = ids(out)
                todo = [p for p in pairs if p['pair_id'] not in done]
                if not todo:
                    log('DONE %s/%s n=%d' % (pop, tool, len(done))); break
                chunk = todo[:a.chunk]
                cf = os.path.join(E1, 'runs', '_chunks', '%s_%s.jsonl' % (pop, tool))
                os.makedirs(os.path.dirname(cf), exist_ok=True)
                with open(cf, 'w', encoding='utf-8', newline='\n') as f:
                    for p in chunk:
                        f.write(json.dumps(p, ensure_ascii=False) + '\n')
                rel = lambda p: WE1 + '/' + os.path.relpath(p, E1).replace('\\', '/')
                cmd = ['wsl', '-d', 'Ubuntu-24.04', '--', 'bash', '-lc',
                       'cd %s && python3 %s --pairs %s --out %s --timeout %d --resume' % (WE1, wrapper, rel(cf), rel(out), a.timeout)]
                cleanup()
                t0 = time.time()
                try:
                    r = subprocess.run(cmd, capture_output=True, text=True, timeout=a.chunk * (a.timeout + 180) + 180,
                                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
                    rc = r.returncode; tail = (r.stdout + r.stderr)[-300:].replace('\n', ' | ')
                except subprocess.TimeoutExpired:
                    rc = 'DRIVER_TIMEOUT'; tail = ''
                got = len(ids(out)) - len(done)
                log('%s/%s chunk=%d new=%d rc=%s %.0fs %s' % (pop, tool, len(chunk), got, rc, time.time() - t0, tail if got == 0 else ''))
                if got == 0:
                    fails += 1
                    if fails >= 3:
                        log('STOP %s/%s after 3 chunks with no progress' % (pop, tool)); break
                else:
                    fails = 0


if __name__ == '__main__':
    main()
