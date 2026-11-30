# SQLWitness — E1 configuration

Status: BUILT (2026-11-28). Smoke-tested only; no full-population runs.

## Upstream
- Source: clone of github.com/wanteatfruit/SQLWitness at commit `bab13266a12694e890d9f85033a396b7d92641c4`, copied into WSL `~/p10tools/sqlwitness/src`.
- License: Apache License 2.0 (`LICENSE` in the repo). The Zenodo artifact (`SQLWitness-artifact.zip`) README says the paper artifact is the same tool; its pinned versions were used.
- Venv: `~/p10tools/sqlwitness/venv` (Python 3.12.3). Packages: sqlwitness 0.1.0, sqlglot 23.12.1, SQLAlchemy 2.0.43, pydantic 2.11.7, psycopg2-binary 2.9.10, lark 1.2.2. These match the artifact's `docker/requirements.txt`.
- DBMS: local PostgreSQL 16.15 (WSL Ubuntu-24.04). The tool works in its own database `p10sw` through the local socket: `SQLWITNESS_POSTGRES_URL=postgresql+psycopg2:///p10sw?host=/var/run/postgresql`.

## Command
`python3 e1/tools/sqlwitness/run_sqlwitness.py --pairs <jsonl> --out <results.jsonl> --timeout 60 [--limit N] [--resume]`
(run inside WSL from `/mnt/d/CODE/odoo-ltdungrs/specs_learning/p10_sql_equivalence_checking_z3`)

## Settings (as in the paper's `experiments/run_sqlwitness.py` defaults)
- `counterexample(..., dialect="postgresql", timeout=60, termination_target_risk=0.05, remove_null/one/literal=False, use_multiprocessing=False)`. Constraints: none.
- groundtruth = q1, candidate = q2. `random.seed(0)` and `PYTHONHASHSEED=0` are set, but the search is still NOT deterministic (see below).
- Schema: all 25 tables from `e1/data/schema_dsb_logos.sql`, with primary keys and no foreign keys (the DDL has none). Type names are mapped to the tool's vocabulary: int->int, decimal(p,s)->float, char(n)/varchar(n)->varchar, date->date, time->time. The tool's generator does not recognise `decimal`. SQLWitness picks the relevant tables itself.
- The tool checks its 60 s timeout only between iterations, so one run can last 77 s. The wrapper kills the process group at 60+20 = 80 s, which gives verdict TIMEOUT.
- Before each run, the wrapper runs `EXPLAIN` on q1 and q2 against the empty true DDL in PostgreSQL 16. If a query is rejected, the verdict is UNSUPPORTED and the PG error is kept.
- Verdict mapping: refuted with no query errors -> NEQ. Refuted where the tool's metadata contains `_query_errors` (the tool treats a failed query as an empty result) -> ERROR, with the counterexample kept. Not refuted -> UNKNOWN; `msg` gives the stop reason (Laplace termination or timeout). Exception -> UNSUPPORTED for parse/unsupported errors, otherwise ERROR. Hard kill -> TIMEOUT. The wrapper never emits EQ.
- Logs are kept, gzipped, in `~/p10tools/sqlwitness/logs/<run>/` (about 0.4-1.5 MB per pair before gzip). Worker schemas and public tables in `p10sw` are dropped after each pair.

## Known limitations seen in the smoke test
1. **Column widths are ignored.** SQLWitness creates every char/varchar column as VARCHAR(256) and every decimal column as FLOAT. Its counterexamples therefore often fail to load under the true DDL (e.g. "value too long for type character(6)"). Both observed SQLWitness counterexamples became REPLAY_ERROR on the true DDL and CONFIRMED on the `--ddl-mode widened` diagnostic replay. Its constraint language has no way to express string length.
2. **Non-deterministic.** Pair bcdea1200343 gave NEQ in 3 of 6 runs with the same seed. The paper reports 10 runs (`RUNS=10`). A single run gives a lower bound only.
3. Queries using MySQL-style `interval 60 days` (sqs_tpcds_003) are rejected by PostgreSQL. This is a property of the pair, not of the tool.
