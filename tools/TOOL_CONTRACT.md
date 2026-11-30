# E1 tool contract (input for build agents)

Repo topic root (Windows): `D:\CODE\odoo-ltdungrs\specs_learning\p10_sql_equivalence_checking_z3\e1\`
WSL path of same: `/mnt/d/CODE/odoo-ltdungrs/specs_learning/p10_sql_equivalence_checking_z3/e1/`
Third-party sources/builds live in WSL `~/p10tools/<tool>/` (NOT in the repo). Only OUR wrapper code goes in `e1/tools/<tool>/`.
Previously cloned sources (read-only copies, may be copied into WSL): `<scratch dir>/clones/`
(SJTU-IPADS_SQLSolver, qed-solver_prover, wanteatfruit_SQLWitness, sfu-db_ParSEval, VeriEQL_VeriEQL). SQLWitness Zenodo artifact zip:
`specs_learning/documents/feature_043_papers/_datasets/sqlwitness/data/SQLWitness-artifact.zip`.

## Inputs
- Pair files `e1/data/*.jsonl`: one JSON per line with at least `pair_id, population, database ('tpcds_sf10'|'dsb'|'tpcds'), q1, q2`.
- Schemas: `e1/data/schema_tpcds_sqlsolver.sql` (Calcite/SQLSolver style), `e1/data/schema_dsb_logos.sql` (PostgreSQL TPC-DS/DSB DDL,
  same tables for TPC-DS and DSB). Use the PostgreSQL DDL for PostgreSQL replay and for refuters that need a DBMS.

## Wrapper CLI (every tool)
`python3 e1/tools/<tool>/run_<tool>.py --pairs <jsonl> --out <results.jsonl> --timeout 60 [--limit N] [--resume]`
- Runs ONE pair at a time, under `nice -n 10`, hard wall-clock timeout per pair (kill the process tree on timeout).
- `--resume`: skip pair_ids already present in `--out` (append-only, flush after every pair) so interrupted runs resume.
- Output line per pair: `{"pair_id", "tool", "tool_version" (git SHA or release), "verdict": EQ|NEQ|UNKNOWN|UNSUPPORTED|ERROR|TIMEOUT,
  "time_s" (wall clock float), "counterexample": null | {"tables": {table: [ {col: value,...}, ... ]}} , "msg": "<=300 chars of raw tool output/error"}`
- Provers (SQLSolver, QED) never emit NEQ unless the tool itself returns a sound NEQ verdict; refuters (SQLWitness, LASSO, ParSEval)
  never emit EQ (a refuter that fails to find a counterexample emits UNKNOWN).
- Do not modify tool semantics. Configuration choices (timeouts, bounds, seeds, dialect) must be recorded in `e1/tools/<tool>/CONFIG.md`
  with the exact upstream commit/version and its LICENSE name.

## Replay harness (refuter agent owns it)
`python3 e1/tools/replay/replay_pg.py --pairs <jsonl> --results <tool results.jsonl> --out <replay.jsonl>`: for every NEQ result, create a fresh
PostgreSQL 16 schema (WSL local cluster) from the PostgreSQL DDL, insert the counterexample rows, run q1 and q2, compare results as multisets
(and as ordered lists when both queries have ORDER BY), emit `{"pair_id","tool","replay": CONFIRMED|NOT_CONFIRMED|UNSTABLE|REPLAY_ERROR, "detail"}`.
UNSTABLE = differs only as ordered lists while multisets equal under LIMIT with ties, or other nondeterminism.

## Rules
- 0 money, no Windows system changes, no Docker Desktop. WSL apt installs are allowed. Check free disk first.
- Max 3 build attempts with the same error per tool; then stop and document the limitation in `CONFIG.md` (status: NOT BUILT, exact error).
- Smoke test: run the wrapper on `--limit 5` of `e1/data/eq_calib_pairs.jsonl` and `--limit 5` of `e1/data/unsafe_neq_calib.jsonl`;
  keep the smoke outputs in `e1/runs/smoke/<tool>_*.jsonl`. Do NOT run the full populations (the orchestrator schedules full runs).
- Never fabricate a verdict. Never read `.env`, `.git/`, `config.yaml`. Do not commit; the orchestrator commits.
