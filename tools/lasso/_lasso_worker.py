# -*- coding: utf-8 -*-
"""One LASSO refutation attempt for one pair (gold=q1, prediction=q2), mirroring experiments/evaluate_lasso.py
lasso_worker for a single prediction. Runs inside the LASSO venv. stdin: JSON job; argv[1]: result JSON path."""
import contextlib
import io
import json
import os
import sys
import time
import traceback


def main():
    job = json.loads(sys.stdin.read())
    out_path = sys.argv[1]
    root = job["lasso_root"]
    sys.path.insert(0, os.path.join(root, "experiments"))
    sys.path.insert(0, os.path.join(root, "sql-execution-tester"))
    sys.path.insert(0, os.path.join(root, "src"))
    t0 = time.time()
    res = {"status": "unrefuted", "phases": []}
    try:
        from main import generate_test_data_with_meta
        from execution_tester import execution_test_batch
        from timeout_utils import run_with_timeout
        ddl, q1, q2, gen_to = job["ddl"], job["q1"], job["q2"], job["gen_timeout"]
        dbc = job["db_config"]
        last_err = None
        for phase, src_q in (("gold", q1), ("pred", q2)):
            g0 = time.time()
            try:
                datasets, meta = run_with_timeout(generate_test_data_with_meta, gen_to, ddl, src_q)
            except TimeoutError:
                datasets, meta = [], {"error_message": f"Timeout after {gen_to}s"}
            except Exception as e:
                datasets, meta = [], {"error_message": str(e)}
            base = [d for d in datasets if "base_dataset" in (getattr(d, "tags", []) or [])
                    or "BaseDatasetStrategy" in (getattr(d, "strategy_name", "") or "")]
            datasets = base + [d for d in datasets if d not in base]
            ph = {"phase": phase, "gen_time": round(time.time() - g0, 3), "num_datasets": len(datasets),
                  "gen_error": (meta.get("error_message") or "")[:500], "tested": 0}
            res["phases"].append(ph)
            for d in datasets:
                dataset_sql = "\n".join(d.insert_statements)
                with contextlib.redirect_stdout(io.StringIO()):
                    r = execution_test_batch(schema=ddl, dataset=dataset_sql, gold_sql=q1, prediction_sqls=[q2],
                                             dialect="postgres", db_config=dbc)[0]
                ph["tested"] += 1
                st = r.get("status", "")
                if st.startswith("NEQ"):
                    res.update(status="refuted", neq_status=st, reason=r.get("reason"), dataset_sql=dataset_sql,
                               strategy=getattr(d, "strategy_name", ""), source=phase)
                    break
                if st.startswith("ERROR"):
                    last_err = f"{st}: {r.get('error_message')}"
            if res["status"] == "refuted":
                break
        res["last_exec_error"] = (last_err or "")[:500]
    except Exception as e:
        res = {"status": "exception", "etype": type(e).__name__, "msg": str(e)[:1500], "tb": traceback.format_exc()[-1500:]}
    res["worker_time"] = time.time() - t0
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, default=str)


if __name__ == "__main__":
    main()
