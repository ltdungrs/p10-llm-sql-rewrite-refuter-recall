# P10 E1 — X4: cause table for the 18 REFUTED pairs of RC-all (dated, declared BEFORE it runs, 2026-11-30)

Trigger: investor final pass M2 (`manuscript/investor_FINAL_P10_2026-11-30.md`). Coordinator request 2026-11-30.
Nothing here changes a pre-registered threshold, rule or classification. `analysis/classified_*` and `metrics.json` are read-only inputs. DIAGNOSTIC. 0 VND. No refuter or prover is re-run; only PostgreSQL 16 on the stored counterexample instances (same method as X1).

## Procedure (fixed here)
`scripts/x4_rc_diag.py` takes every pair with state REFUTED in `analysis/classified_rc_all.jsonl` (18 pairs; 6 of them in H*), loads each replay-confirmed counterexample of each confirming refuter (LASSO under the true DDL; SQLWitness under the A2 repaired instance), runs q1 and q2 on PG16 with the existing `replay_pg` functions in forward and reversed insertion order, and records: row counts, first rows of both outputs, exact multiset equality, tolerance-0.01 multiset equality, per-cell differences, presence of LIMIT in both queries, and the instance row counts.

## Cause categories (same vocabulary as X1)
1. refuter bug: the counterexample does not reproduce on the second run, or errors in only one query.
2. replay/DDL artifact: the difference arises from loading (width, precision, NOT NULL), not from the queries.
3. dialect/label artifact: the pair differs through a translation choice (type, cast width, projected column) while the rewrite's intent is equal.
4. precision only: equal at absolute tolerance 0.01 in every cell and equal row counts.
5. genuine: the queries return different results by SQL semantics (for example an aggregate over empty input giving NULL against 0, a dropped predicate, a changed join).
6. undetermined: the cause cannot be read from the stored output. It is reported as undetermined and is not forced into another category.

Categories are assigned by reading the printed outputs and the query text; they are not produced by a threshold. A pair confirmed by two refuters with two different causes is listed once per cause and counted once at pair level under "mixed".

## Reporting rule
The table is reported as a diagnosis of the lower-bound count. It does not change REFUTED counts, the gate, or any rate.
