#!/usr/bin/env python3
import argparse
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from prover_common import clip, done_ids, load_pairs, one_line, run_limited, strip_sql_comments  # noqa: E402

E1 = os.path.dirname(os.path.dirname(HERE))
HOME = os.path.expanduser("~")
T = os.path.join(HOME, "p10tools")
JAVA19 = os.path.join(T, "jdk19", "bin", "java")
PARSER_JAR = os.path.join(T, "qed-parser", "target", "qed-parser-1.0-SNAPSHOT-jar-with-dependencies.jar")
PROVER = os.path.join(T, "qed-prover", "target", "release", "qed-prover")
TOOL_VERSION = "QED-prover@3b726208be843d59064c06d4c4353e783357dc33+parser@684daf23e5c2595726d3411ff3dc04b1c38a4409"
UNSUP_PAT = re.compile(r"not (yet )?(implemented|supported)|unimplemented|unsupported|todo", re.I)


def schema_ddl(path):
    txt = strip_sql_comments(open(path, encoding="utf-8").read())
    stmts = [" ".join(s.split()) for s in txt.split(";")]
    return ";\n".join(s for s in stmts if s.lower().startswith("create ")) + ";\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=60)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--schema", default=os.path.join(E1, "data", "schema_tpcds_sqlsolver.sql"))
    ap.add_argument("--keep-dir", help="copy per-pair .sql/.json here for debugging")
    a = ap.parse_args()

    ddl = schema_ddl(a.schema)
    pairs = load_pairs(a.pairs, a.limit)
    skip = done_ids(a.out) if a.resume else set()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    env = dict(os.environ)
    with open(a.out, "a" if a.resume else "w", encoding="utf-8") as fo:
        for p in pairs:
            pid = p["pair_id"]
            if pid in skip:
                continue
            t0 = time.monotonic()
            stage, verdict, msg, extra = "parser", None, "", {}
            with tempfile.TemporaryDirectory(dir=T) as td:
                sqlf = os.path.join(td, "pair.sql")
                with open(sqlf, "w", encoding="utf-8") as f:
                    f.write(ddl + one_line(p["q1"]) + ";\n" + one_line(p["q2"]) + ";\n")
                cmd = [JAVA19, "-Xmx4g", "--enable-preview", "--add-opens=java.base/java.lang.reflect=ALL-UNNAMED",
                       "-jar", PARSER_JAR, sqlf]
                to, rc, out, _ = run_limited(cmd, a.timeout, cwd=td, env=env)
                jf = os.path.join(td, "pair.json")
                if to:
                    verdict, msg = "TIMEOUT", "parser timeout; " + out[-200:]
                elif not os.path.exists(jf):
                    lines = [ln for ln in out.splitlines() if ln.strip() and not ln.startswith(("SLF4J", "\t", "In file:"))]
                    err = " ".join(lines)
                    verdict, msg = "UNSUPPORTED", "parser failed rc=%s; %s" % (rc, err[:280])
                else:
                    stage = "prover"
                    remaining = a.timeout - (time.monotonic() - t0)
                    if remaining <= 0:
                        verdict, msg = "TIMEOUT", "budget exhausted by parser"
                    else:
                        to, rc, out, _ = run_limited([PROVER, jf], remaining, cwd=td, env=env)
                        m = re.search(r"Equivalence is (not )?provable", out)
                        st = re.search(r"Stats \{([^}]*)\}", out)
                        if st:
                            extra["qed_stats"] = clip(st.group(1), 400)
                        if to:
                            verdict, msg = "TIMEOUT", "prover timeout"
                        elif m and not m.group(1):
                            verdict, msg = "EQ", "Equivalence is provable"
                        elif m:
                            verdict, msg = "UNKNOWN", "Equivalence is not provable (QED gives no refutation)"
                        else:
                            tail = out[-600:]
                            if "Panic" in out or "panicked" in out:
                                pm = re.search(r"panicked at [^\n]*\n?([^\n]*)", out)
                                ptxt = pm.group(0) if pm else tail
                                verdict = "UNSUPPORTED" if UNSUP_PAT.search(ptxt) else "ERROR"
                                msg = "prover panic; " + ptxt
                            elif "Not successfully parsed" in out or "ParseErr" in out:
                                verdict, msg = "ERROR", "prover JSON parse error; " + tail
                            else:
                                verdict, msg = "ERROR", "rc=%s; %s" % (rc, tail)
                if a.keep_dir:
                    d = os.path.join(a.keep_dir, pid)
                    os.makedirs(d, exist_ok=True)
                    for fn in os.listdir(td):
                        shutil.copy(os.path.join(td, fn), d)
            dt = time.monotonic() - t0
            rec = {"pair_id": pid, "tool": "qed", "tool_version": TOOL_VERSION, "verdict": verdict,
                   "time_s": round(dt, 3), "counterexample": None, "msg": clip(msg),
                   "stage": stage, "population": p.get("population")}
            rec.update(extra)
            fo.write(json.dumps(rec, ensure_ascii=False) + "\n")
            fo.flush()
            print(pid, verdict, "%.1fs" % dt, clip(msg, 160), flush=True)


if __name__ == "__main__":
    main()
