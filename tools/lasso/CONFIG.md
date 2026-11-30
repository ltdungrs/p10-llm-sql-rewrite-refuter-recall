# LASSO — E1 configuration

Status: BUILT (2026-11-28). Pure Python: no Java build and no LLM at runtime. The LLM was used only while the tool was being written; `prompts/` holds development prompts, and src/ and sql-execution-tester/ make no API calls. Smoke-tested only.

## Upstream (two repositories)
| Repo | Commit | License |
|---|---|---|
| gitlab.com/xdata/lasso (artifact URL in the paper), clone `~/p10tools/lasso` | `2d1ade3edededc121983d2158cd4ebc4444a2c35` (2026-11-04) | **No LICENSE file** at the repo root; only experiments/SpotIt-plus and experiments/ParSEval carry their own. Its README says: "The latest version of this repository is available on GitHub: https://github.com/xdata-lasso/lasso" |
| github.com/xdata-lasso/lasso, clone `~/p10tools/lasso_gh` (depth 1) — **the one used** | `f14b283e84845f985fe7e0cd4e82d0cff325c629` (2026-11-06) | **Apache License 2.0** (`LICENSE`, "Apache License Version 2.0, January 2004"; GitHub API spdx_id Apache-2.0) |

We use the GitHub version because it is licensed and the GitLab README points to it. Its src/ and sql-execution-tester/ differ from the GitLab snapshot (newer code, e.g. an added anti_join_attack). Record this as a version difference from the paper artifact.

- Venv: `~/p10tools/lasso_gh/venv` (Python 3.12.3) from the unpinned `requirements.txt`: sqlglot 30.35.0, z3-solver 5.4.1.0, Faker 40.63.0, psycopg2-binary 2.9.13 (plus sqlparse, tqdm, questionary, python-dateutil).
- DBMS: local PostgreSQL 16.15 through the socket. LASSO's execution tester creates one throw-away database `test_db_<uuid>` per tested dataset (admin db `p10lasso`). The wrapper drops any leftovers after each pair.

## Command
`python3 e1/tools/lasso/run_lasso.py --pairs <jsonl> --out <results.jsonl> --timeout 60 [--limit N] [--resume]`

## Settings
- Mirrors `experiments/evaluate_lasso.py::lasso_worker` for one prediction. It generates datasets from q1 (gold, base dataset first) and tests q2 on each, stopping at the first NEQ. If q2 is not refuted, it generates datasets from q2 and tests again.
- The execution tester runs with `dialect="postgres"` and its own defaults: strict_type_checking=False, ignore_order_for_order_by=False, strict_column_ordering=True, allow_extra_columns_in_q2=True.
- Data-generation timeout = 30 s per call (= `--timeout`/2, the evaluate_lasso default). Testing has no budget of its own, so the wrapper's hard kill at 60+20 = 80 s bounds the pair.
- DDL = `e1/data/schema_dsb_logos.sql` (true TPC-DS/DSB DDL) for generation and execution.
- Same `EXPLAIN` precheck on PostgreSQL as SQLWitness -> UNSUPPORTED.
- Verdict mapping: execution status NEQ or NEQ_SCO -> NEQ. NEQ_SCO means column-order-only; it is noted in `msg`. ERROR_* results do NOT count as refutation, which differs from `src/main.py::evaluate_predictions`: that function counts ERROR as NEQ. No dataset generated and generation errors -> UNSUPPORTED; generation timed out -> TIMEOUT; otherwise UNKNOWN. A hard kill -> TIMEOUT. The wrapper never emits EQ.
- The counterexample is the killing dataset's INSERT SQL, loaded into a scratch schema with the true DDL and read back as `{"tables": ...}`.

## Smoke-test observations
- Large TPC-DS queries (huge IN-lists, many tables) often hit the 30 s generation timeout for both queries (2 of 5 NEQ-calib pairs).
- Many generated datasets do not load under the true DDL ("value too long for type character(2)", "numeric field overflow"). LASSO skips them as ERROR_DATASET_LOADING, which lowers recall. Its NEQ counterexamples are generated on the true DDL, so they replay cleanly.
