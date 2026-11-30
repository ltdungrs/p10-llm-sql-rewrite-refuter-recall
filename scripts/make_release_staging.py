# Builds the staging tree of the P10 release package OUTSIDE the repo and writes a manifest in which every entry points to a file that is present.
# Usage: python -I make_release_staging.py <staging_dir>      (staging_dir must not exist or be empty; nothing is committed or uploaded)
# It copies gitignored files that the manifests need (data/*.jsonl, run log, smoke runs) into the staging tree only.
import os, sys, shutil, hashlib, subprocess
E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ST = os.path.abspath(sys.argv[1])
assert not os.path.exists(ST) or not os.listdir(ST), 'staging dir not empty'
os.makedirs(ST, exist_ok=True)
SKIP_DIRS = {'__pycache__', '_chunks', 'norm', 'build', 'pg', 'template'}
INCL = ['data', 'runs', 'analysis', 'scripts', 'tools']
FILES = ['PLAN_E1_PREREG_2026-11-28.md', 'DEVIATION_R2_2026-11-30.md', 'DEVIATION_X4_2026-11-30.md', 'E1_RESULTS_2026-11-30.md', 'R2_DIAGNOSIS_2026-11-30.md']
MAN = ['sections', 'generated', 'refs', 'build.py', 'submission_meta.json']
copied = 0


def cp(src, rel):
    global copied
    d = os.path.join(ST, rel)
    os.makedirs(os.path.dirname(d), exist_ok=True)
    b = open(src, 'rb').read()
    if not rel.endswith(('.png', '.pdf', '.xlsx', '.sql')):
        b = b.replace(bytes([13, 10]), bytes([10]))
    open(d, 'wb').write(b); copied += 1


for top in INCL:
    for root, dirs, files in os.walk(os.path.join(E1, top)):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.endswith(('.pyc',)) or f.startswith('E1_SHA256SUMS') or f == 'SHA256SUMS.txt':
                continue
            src = os.path.join(root, f); rel = os.path.relpath(src, E1).replace(os.sep, '/')
            if rel == 'runs/run_all.log':
                rel = 'runs/run_all_log_2026-11-28_30.txt'
            cp(src, rel)
for f in FILES:
    cp(os.path.join(E1, f), f)
for m in MAN:
    p = os.path.join(E1, 'manuscript', m)
    if os.path.isdir(p):
        for root, dirs, files in os.walk(p):
            for f in files:
                if f.endswith(('.aux', '.log')): continue
                src = os.path.join(root, f); cp(src, 'manuscript/' + m + '/' + os.path.relpath(src, p).replace(os.sep, '/'))
    else:
        cp(p, 'manuscript/' + m)
lines = []
for root, dirs, files in os.walk(ST):
    for f in files:
        p = os.path.join(root, f); rel = os.path.relpath(p, ST).replace(os.sep, '/')
        if rel == 'SHA256SUMS.txt': continue
        data = open(p, 'rb').read()
        assert b'\r' not in data or rel.endswith(('.png', '.pdf', '.sql')), 'CR byte in ' + rel
        lines.append('%s *%s' % (hashlib.sha256(data).hexdigest(), rel))
lines.sort(key=lambda s: s.split('*', 1)[1])
open(os.path.join(ST, 'SHA256SUMS.txt'), 'w', encoding='utf-8', newline='\n').write('\n'.join(lines) + '\n')
print('files copied', copied, 'manifest entries', len(lines))
r = subprocess.run(['sha256sum', '-c', 'SHA256SUMS.txt'], cwd=ST, capture_output=True, text=True)
bad = [l for l in r.stdout.splitlines() if not l.endswith(': OK')]
print('sha256sum -c exit', r.returncode, 'OK', len(r.stdout.splitlines()) - len(bad), 'not-OK', len(bad), 'stderr lines', len(r.stderr.splitlines()))
for l in bad[:10]: print(l)
