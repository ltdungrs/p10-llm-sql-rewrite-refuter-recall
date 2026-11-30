#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E1 wrapper for SQLWitness (refuter). Runs inside WSL with the system python3.

python3 e1/tools/sqlwitness/run_sqlwitness.py --pairs <jsonl> --out <results.jsonl> --timeout 60 [--limit N] [--resume]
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

TOOL = "sqlwitness"
HOME = os.path.expanduser("~/p10tools/sqlwitness")
VENV_PY = os.environ.get("SQLWITNESS_PY", os.path.join(HOME, "venv", "bin", "python"))
SRC = os.path.join(HOME, "src")
SW_DB = os.environ.get("SQLWITNESS_DB", "p10sw")
SW_URL = f"postgresql+psycopg2:///{SW_DB}?host=/var/run/postgresql"
GRACE_S = 20
TYPE_MAP = {"int": "int", "integer": "int", "decimal": "float", "numeric": "float", "char": "varchar",
            "varchar": "varchar", "date": "date", "time": "time"}


def sw_schema(ddl_tables):
    out = []
    for t in ddl_tables:
        pk = set(t["pk"])
        conv = lambda c: {"Name": c[0], "Type": TYPE_MAP.get(c[1].split("(")[0], "varchar")}  # noqa: E731
        out.append({"TableName": t["name"], "PKeys": [conv(c) for c in t["columns"] if c[0] in pk],
                    "FKeys": [], "Others": [conv(c) for c in t["columns"] if c[0] not in pk]})
    return out


def to_contract_cex(data):
    tables = {}
    for t, rows in (data or {}).items():
        if t.startswith("_") or not isinstance(rows, list) or not rows:
            continue
        header = rows[0]
        tables[t] = [dict(zip(header, r)) for r in rows[1:]]
    return {"tables": tables}


def cleanup_db():
    import psycopg2
    try:
        conn = psycopg2.connect(f"dbname={SW_DB} host=/var/run/postgresql")
        conn.autocommit = True
        cur = conn.cursor()
        cur.execute("select pg_terminate_backend(pid) from pg_stat_activity where datname=%s and pid<>pg_backend_pid()", (SW_DB,))
        cur.execute("SET lock_timeout = '20s'")
        cur.execute("select nspname from pg_namespace where nspname like 'worker_schema_%'")
        for (s,) in cur.fetchall():
            cur.execute(f'DROP SCHEMA IF EXISTS "{s}" CASCADE')
        cur.execute("select tablename from pg_tables where schemaname='public'")
        for (t,) in cur.fetchall():
            cur.execute(f'DROP TABLE IF EXISTS public."{t}" CASCADE')
        conn.close()
    except Exception as e:
        print("cleanup warning:", e, flush=True)


def run_pair(pair, schema, ddl_text, timeout, version, logdir):
    rec = {"pair_id": pair["pair_id"], "tool": TOOL, "tool_version": version, "verdict": "ERROR",
           "time_s": 0.0, "counterexample": None, "msg": ""}
    t0 = time.time()
    pre = C.pg_precheck(pair["q1"], pair["q2"], ddl_text)
    if pre:
        rec.update(verdict="UNSUPPORTED", time_s=round(time.time() - t0, 3), msg=C.short(pre))
        return rec
    fd, res_path = tempfile.mkstemp(prefix="sw_res_", suffix=".json", dir=logdir)
    os.close(fd)
    os.remove(res_path)
    job = json.dumps({"schema": schema, "q1": pair["q1"], "q2": pair["q2"], "timeout": timeout, "seed": 0})
    env = dict(os.environ, SQLWITNESS_POSTGRES_URL=SW_URL, PYTHONHASHSEED="0")
    log_path = os.path.join(logdir, f"{pair['pair_id']}.log")
    rc, el = C.run_with_hard_timeout([VENV_PY, "-I", os.path.join(HERE, "_sw_worker.py"), res_path], job,
                                     timeout + GRACE_S, log_path, env=env)
    cleanup_db()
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
        m = f"{res['etype']}: {res['msg']}"
        low = m.lower()
        unsup = res["etype"] in ("ParseError", "TokenError", "UnsupportedError", "NotImplementedError") or \
            "unsupported" in low or "parse" in low
        rec.update(verdict="UNSUPPORTED" if unsup else "ERROR", msg=C.short(m))
        return rec
    if res["status"] != "done":
        rec.update(verdict="ERROR", msg=C.short(res.get("msg", "")))
        return rec
    iters = res.get("iterations")
    if res["refuted"]:
        data = res.get("data") or {}
        qerr = data.get("_query_errors") if isinstance(data, dict) else None
        cex = to_contract_cex(data)
        if qerr:
            rec.update(verdict="ERROR", counterexample=cex,
                       msg=C.short(f"tool reported a difference that relies on query error(s) {qerr}; iterations={iters}"))
        else:
            rec.update(verdict="NEQ", counterexample=cex,
                       msg=C.short(f"counterexample found after {iters} iterations in {res['elapsed']:.2f}s"))
    else:
        rec.update(verdict="UNKNOWN", msg=C.short(f"no counterexample; iterations={iters}; tool elapsed={res['elapsed']:.2f}s; "
                                                  f"stop={stop_reason(log_path)}"))
    return rec


def stop_reason(log_path):
    keys = ("Statistical termination", "Timeout", "timeout reached", "PARSE ERROR", "falling back", "Early termination")
    hits = []
    try:
        with open(log_path, encoding="utf-8", errors="replace") as f:
            for line in f:
                if any(k in line for k in keys):
                    hits.append(line.strip())
    except Exception:
        pass
    return " | ".join(dict.fromkeys(hits))[-160:] or "budget exhausted"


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
    schema = sw_schema(C.parse_ddl(ddl_text))
    version = C.git_sha(SRC)
    logdir = os.path.join(HOME, "logs", os.path.basename(a.out).replace(".jsonl", ""))
    os.makedirs(logdir, exist_ok=True)
    for p in pairs:
        if p["pair_id"] in done:
            continue
        rec = run_pair(p, schema, ddl_text, a.timeout, version, logdir)
        C.append_jsonl(a.out, rec)
        lp = os.path.join(logdir, f"{p['pair_id']}.log")
        if os.path.exists(lp):
            os.system(f"gzip -f '{lp}'")
        print(json.dumps({k: rec[k] for k in ("pair_id", "verdict", "time_s", "msg")}, ensure_ascii=False)[:400], flush=True)


if __name__ == "__main__":
    main()
