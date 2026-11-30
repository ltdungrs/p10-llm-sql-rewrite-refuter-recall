# -*- coding: utf-8 -*-
"""One SQLWitness search for one pair. Runs inside the SQLWitness venv. stdin: JSON job; argv[1]: result JSON path."""
import json
import random
import sys
import time
import traceback


def main():
    job = json.loads(sys.stdin.read())
    out_path = sys.argv[1]
    t0 = time.time()
    res = {"status": "error", "msg": ""}
    try:
        random.seed(job.get("seed", 0))
        from sqlwitness import counterexample
        refuted, data, elapsed, iters = counterexample(
            schema=job["schema"], constraints="", groundtruth_query=job["q1"], candidate_query=job["q2"],
            timeout=job["timeout"], dialect="postgresql", use_multiprocessing=False,
        )
        res = {"status": "done", "refuted": bool(refuted), "data": data, "elapsed": elapsed, "iterations": iters}
    except Exception as e:
        res = {"status": "exception", "etype": type(e).__name__, "msg": str(e)[:2000],
               "tb": traceback.format_exc()[-1500:]}
    res["worker_time"] = time.time() - t0
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(res, f, default=str)


if __name__ == "__main__":
    main()
