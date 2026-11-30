#!/usr/bin/env python3
import argparse
import json
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from prover_common import clip, done_ids, load_pairs, one_line, run_limited  # noqa: E402

E1 = os.path.dirname(os.path.dirname(HERE))
HOME = os.path.expanduser("~")
SQS = os.path.join(HOME, "p10tools", "sqlsolver")
JAR = os.path.join(SQS, "build", "libs", "sqlsolver-v1.1.0.jar")
DRIVER = os.path.join(SQS, "driver")
LIB = os.path.join(SQS, "lib")
TOOL_VERSION = "SQLSolver@dcc2a91d8971a4c4d30b055f99d7d8428a1b754b(v1.1.0)"


def classify(out, timed_out, rc, neq_mode):
    diags = dict(re.findall(r"^DIAG (\S+) (.*)$", out, re.M))
    m = re.search(r"^RESULT (\S+)$", out, re.M)
    raw = m.group(1) if m else None
    fe_fail = [k + ":" + v for k, v in diags.items() if v != "OK"]
    if timed_out:
        return "TIMEOUT", raw, fe_fail
    if raw is None:
        return "ERROR", raw, fe_fail
    if raw == "EQ":
        return "EQ", raw, fe_fail
    if raw == "TIMEOUT":
        return "TIMEOUT", raw, fe_fail
    if raw == "NEQ":
        return ("NEQ" if neq_mode == "raw" else "UNKNOWN"), raw, fe_fail
    if raw == "UNKNOWN":
        return ("UNSUPPORTED" if fe_fail else "UNKNOWN"), raw, fe_fail
    return "ERROR", raw, fe_fail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--schema", default=os.path.join(E1, "data", "schema_tpcds_sqlsolver.sql"))
    ap.add_argument("--neq-mode", choices=["unknown", "raw"], default="unknown",
                    help="SQLSolver NEQ is heuristic (not a sound refutation); default maps it to UNKNOWN")
    ap.add_argument("--jvm-heap", default="4g")
    a = ap.parse_args()

    pairs = load_pairs(a.pairs, a.limit)
    skip = done_ids(a.out) if a.resume else set()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    env = dict(os.environ, LD_LIBRARY_PATH=LIB)
    mode = "a" if a.resume else "w"
    with open(a.out, mode, encoding="utf-8") as fo, tempfile.TemporaryDirectory(dir=os.path.join(HOME, "p10tools")) as td:
        for p in pairs:
            pid = p["pair_id"]
            if pid in skip:
                continue
            q1f, q2f = os.path.join(td, "q1.sql"), os.path.join(td, "q2.sql")
            with open(q1f, "w", encoding="utf-8") as f:
                f.write(one_line(p["q1"]) + "\n")
            with open(q2f, "w", encoding="utf-8") as f:
                f.write(one_line(p["q2"]) + "\n")
            cmd = ["java", "-Xmx" + a.jvm_heap, "-Djava.library.path=" + LIB,
                   "-cp", JAR + ":" + DRIVER, "SqlSolverDriver", q1f, q2f, a.schema]
            timed_out, rc, out, dt = run_limited(cmd, a.timeout, cwd=SQS, env=env)
            verdict, raw, fe_fail = classify(out, timed_out, rc, a.neq_mode)
            keep = [ln for ln in out.splitlines() if ln.startswith(("DIAG", "RESULT", "EXCEPTION"))
                    or "Exception" in ln or "Error" in ln]
            msg = ("timeout after %.0fs; " % a.timeout if timed_out else "") + "rc=%s; " % rc + " | ".join(keep)
            rec = {"pair_id": pid, "tool": "sqlsolver", "tool_version": TOOL_VERSION, "verdict": verdict,
                   "time_s": round(dt, 3), "counterexample": None, "msg": clip(msg),
                   "raw_verdict": raw, "frontend_fail": fe_fail, "population": p.get("population")}
            fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fo.flush()
            print(pid, verdict, raw, "%.1fs" % dt, flush=True)


if __name__ == "__main__":
    main()
