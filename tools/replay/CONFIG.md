# PostgreSQL replay harness — E1 configuration

Status: BUILT (2026-11-28).

- DBMS: PostgreSQL 16.15 (Ubuntu 16.15-0ubuntu0.24.04.1), apt package in WSL Ubuntu-24.04. License: PostgreSQL License. Start it with `sudo -n service postgresql start`, which is needed after every WSL restart. Role `root` (superuser, peer auth over `/var/run/postgresql`); databases: `p10e1` (replay and precheck), `p10sw` (SQLWitness), `p10lasso` (LASSO admin db).
- Driver: system `python3-psycopg2` 2.9.9 (apt). Connection string from `P10_PGDSN`, default `dbname=p10e1 host=/var/run/postgresql`.
- Command: `python3 e1/tools/replay/replay_pg.py --pairs <jsonl> --results <tool results.jsonl> --out <replay.jsonl> [--timeout 30] [--resume] [--ddl-mode true|widened]`

## Procedure for each result with verdict NEQ
1. Create a fresh schema `replay_<pair>_<pid>` and load `e1/data/schema_dsb_logos.sql`.
2. Insert the counterexample rows with parameterised INSERTs, so PostgreSQL coerces each value to the column type. If loading fails, the outcome is REPLAY_ERROR ("not loadable under the replay DDL").
3. Run q1 and q2 with `statement_timeout` = 30 s. Values are normalised: numbers are rounded to 6 decimal places and trailing zeros removed, so 1.50 equals 1.5; NULL stays NULL.
4. Classify:
   - multisets differ and no binding LIMIT -> CONFIRMED.
   - multisets differ under a binding top-level LIMIT/FETCH (limit <= row count): re-run on a second instance with rows inserted in reverse order. Same output -> CONFIRMED (detail `limit_binding_stable`); otherwise UNSTABLE.
   - multisets equal and both queries have a top-level ORDER BY but the ordered lists differ: reverse-order check. Stable -> CONFIRMED (detail `order_only`); otherwise UNSTABLE.
   - equal -> NOT_CONFIRMED.
   - either query errors -> REPLAY_ERROR. If exactly one errors, the detail starts `ERROR_ASYMMETRIC`; the orchestrator decides how to count it.
5. Drop the schema.

Top-level ORDER BY/LIMIT detection: string literals, comments and all parenthesised text are removed, then the remainder is matched with a regex.

- `--ddl-mode widened` is a DIAGNOSTIC ONLY. It uses the column types SQLWitness itself creates (varchar(256), double precision, bigint) and checks whether the tool's own claim reproduces. It must NOT be counted as REFUTED under prereg section 3, which requires the true DDL. Every output record carries `ddl_mode`.
- Self-test on hand-made pairs (scratch): reason_sk >= 18 vs > 18 with row 18 -> CONFIRMED; equivalent pair -> NOT_CONFIRMED; tie under ORDER BY ... LIMIT 1 -> UNSTABLE; ORDER BY asc vs desc -> CONFIRMED (order_only); 'default1' into char(1) -> REPLAY_ERROR; avg vs sum*1.0/count -> NOT_CONFIRMED.
