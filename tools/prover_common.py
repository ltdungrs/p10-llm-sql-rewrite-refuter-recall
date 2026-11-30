import json
import os
import signal
import subprocess
import time


def strip_sql_comments(sql):
    out = []
    i, n = 0, len(sql)
    in_str = False
    while i < n:
        c = sql[i]
        if in_str:
            out.append(c)
            if c == "'":
                if i + 1 < n and sql[i + 1] == "'":
                    out.append("'")
                    i += 1
                else:
                    in_str = False
            i += 1
            continue
        if c == "'":
            in_str = True
            out.append(c)
            i += 1
        elif sql.startswith("--", i):
            j = sql.find("\n", i)
            i = n if j < 0 else j
        elif sql.startswith("/*", i):
            j = sql.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        else:
            out.append(c)
            i += 1
    return "".join(out)


def one_line(sql):
    s = " ".join(strip_sql_comments(sql).split())
    while s.endswith(";"):
        s = s[:-1].rstrip()
    return s


def load_pairs(path, limit=None):
    rows = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
            if limit and len(rows) >= limit:
                break
    return rows


def done_ids(out_path):
    ids = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                try:
                    ids.add(json.loads(line)["pair_id"])
                except Exception:
                    pass
    return ids


def run_limited(cmd, timeout, cwd=None, env=None):
    t0 = time.monotonic()
    p = subprocess.Popen(["nice", "-n", "10"] + cmd, cwd=cwd, env=env, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, start_new_session=True)
    timed_out = False
    try:
        out, _ = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        timed_out = True
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        out, _ = p.communicate()
    return timed_out, p.returncode, out.decode("utf-8", "replace"), time.monotonic() - t0


def clip(s, n=300):
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 3] + "..."
