#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E1 wrapper for LASSO (refuter). Runs inside WSL with the system python3.

python3 e1/tools/lasso/run_lasso.py --pairs <jsonl> --out <results.jsonl> --timeout 60 [--limit N] [--resume]
"""
import argparse
import json
import os
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "common"))
import e1common as C  # noqa: E402

TOOL = "lasso"
ROOT = os.environ.get("LASSO_ROOT", os.path.expanduser("~/p10tools/lasso_gh"))
VENV_PY = os.environ.get("LASSO_PY", os.path.join(ROOT, "venv", "bin", "python"))
HOME = os.path.expanduser("~/p10tools/lasso_runs")
GRACE_S = 20
DB_CONFIG = {"host": "/var/run/postgresql", "port": 5432, "user": os.environ.get("USER", "root"), "password": "",
             "dbname": "p10lasso"}


def cleanup_dbs():
    import psycopg2
    try:
        conn = psycopg2.connect("dbname=p10lasso host=/var/run/postgresql")
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("select datname from pg_database where datname ~ '^test_db_[0-9a-f]{32}$'")
        for (d,) in cur.fetchall():
            cur.execute(f'DROP DATABASE IF EXISTS "{d}" WITH (FORCE)')
        conn.close()
    except Exception as e:
        print("cleanup warning:", e, flush=True)


def run_pair(pair, ddl_text, timeout, version, logdir):
    rec = {"pair_id": pair["pair_id"], "tool": TOOL, "tool_version": version, "verdict": "ERROR",
           "time_s": 0.0, "counterexample": None, "msg": ""}
    t0 = time.time()
    pre = C.pg_precheck(pair["q1"], pair["q2"], ddl_text)
    if pre:
        rec.update(verdict="UNSUPPORTED", time_s=round(time.time() - t0, 3), msg=C.short(pre))
        return rec
    fd, res_path = tempfile.mkstemp(prefix="lasso_res_", suffix=".json", dir=logdir)
    os.close(fd)
    os.remove(res_path)
    gen_to = max(5, int(timeout // 2))
    job = json.dumps({"lasso_root": ROOT, "ddl": ddl_text, "q1": pair["q1"], "q2": pair["q2"],
                      "gen_timeout": gen_to, "db_config": DB_CONFIG})
    log_path = os.path.join(logdir, f"{pair['pair_id']}.log")
    env = dict(os.environ, PYTHONHASHSEED="0")
    rc, _ = C.run_with_hard_timeout([VENV_PY, "-I", os.path.join(HERE, "_lasso_worker.py"), res_path], job,
                                    timeout + GRACE_S, log_path, env=env)
    cleanup_dbs()
    rec["time_s"] = round(time.time() - t0, 3)
    if rc is None:
        rec.update(verdict="TIMEOUT", msg=f"hard wall-clock kill at {timeout + GRACE_S}s; " + C.tail_file(log_path, 200))
        return rec
    if not os.path.exists(res_path):
        rec.update(verdict="ERROR", msg=f"worker rc={rc}, no result; " + C.tail_file(log_path, 250))
        return rec
    with open(res_path, encoding="utf-8") as f:
        res = json.load(f)
    os.remove(res_path)
    if res["status"] == "exception":
        rec.update(verdict="ERROR", msg=C.short(f"{res['etype']}: {res['msg']}"))
        return rec
    phases = "; ".join(f"{p['phase']}:{p['num_datasets']}ds/{p['tested']}tested/{p['gen_time']}s"
                       + (f" genErr={p['gen_error'][:80]}" if p["gen_error"] else "") for p in res.get("phases", []))
    if res["status"] == "refuted":
        tables, err = C.sql_dataset_to_tables(res["dataset_sql"], ddl_text)
        if tables is None:
            rec.update(verdict="ERROR", msg=C.short(f"{res['neq_status']} found but dataset not loadable: {err}"))
            return rec
        rec.update(verdict="NEQ", counterexample={"tables": tables},
                   msg=C.short(f"{res['neq_status']} reason={res.get('reason')} source={res.get('source')} "
                               f"strategy={res.get('strategy')}; {phases}"))
        return rec
    gen_errs = [p["gen_error"] for p in res.get("phases", []) if p["gen_error"]]
    tested = sum(p["tested"] for p in res.get("phases", []))
    if tested == 0 and gen_errs and not any(e.startswith("Timeout") for e in gen_errs):
        rec.update(verdict="UNSUPPORTED", msg=C.short(f"data generation failed for both queries: {phases}"))
    elif tested == 0 and gen_errs:
        rec.update(verdict="TIMEOUT", msg=C.short(f"data generation timed out: {phases}"))
    else:
        rec.update(verdict="UNKNOWN", msg=C.short(f"no counterexample; {phases}; lastExecErr={res.get('last_exec_error', '')[:80]}"))
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=int, default=60)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--resume", action="store_true")
    a = ap.parse_args()
    pairs = C.load_pairs(a.pairs, a.limit)
    if not a.resume and os.path.exists(a.out):
        os.remove(a.out)
    done = C.done_ids(a.out) if a.resume else set()
    ddl_text = C.read_ddl()
    version = C.git_sha(ROOT)
    logdir = os.path.join(HOME, "logs", os.path.basename(a.out).replace(".jsonl", ""))
    os.makedirs(logdir, exist_ok=True)
    for p in pairs:
        if p["pair_id"] in done:
            continue
        rec = run_pair(p, ddl_text, a.timeout, version, logdir)
        C.append_jsonl(a.out, rec)
        print(json.dumps({k: rec[k] for k in ("pair_id", "verdict", "time_s", "msg")}, ensure_ascii=False)[:400], flush=True)


if __name__ == "__main__":
    main()
