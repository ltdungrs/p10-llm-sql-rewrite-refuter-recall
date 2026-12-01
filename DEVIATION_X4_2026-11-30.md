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

## Addendum X4-A1 (2026-12-01, external review item C; written before the new categories were counted)
Trigger: the external reviewer observed that 11 of 18 REFUTED pairs (4 of 6 in H*) carried the cause "undetermined". Nothing is re-run: no refuter, no prover, no PostgreSQL. scripts/x4_addendum_causes.py re-reads, for the 11 pairs, the stored counterexample instances (runs/*/*.jsonl), the stored outputs (analysis/x4_rc_diag.json) and the query text (data/rc_all_pairs.jsonl), assigns one of five new categories and checks each stated mechanism on the stored instance (analysis/x4_addendum_checks_2026-12-01.json; a failed check keeps the pair undetermined). v1 is kept as analysis/x4_rc_causes_v1_2026-11-30.json. No counterfactual edit was executed, so the new categories are reads, not experiments, and the manuscript says so. REFUTED counts, the gate and all rates are unchanged.

## Addendum X4-A2 (2026-12-01, user decision: run the counterfactuals; edits fixed in scripts/x4_counterfactual.py before the first run)
For each of the 11 pairs and each confirming instance (LASSO true DDL, SQLWitness repaired), q1 and q2 are run unedited (must differ) and after ONE edit that removes the claimed mechanism: months outside 1..12 or NULL set to 6; NULL partition key set to a constant; the LAG/LEAD neighbour filter psum/nsum IS NOT NULL added around q2; the CAST(i_size AS CHAR(5)) removed from q2; for the date-key pair, deletion of date rows whose key is inside the range but whose date is outside it. Result (analysis/x4_counterfactual_2026-12-01.json): all 11 pairs become multiset-equal after the edit (15 of 15 instance runs outside the two date-key partial edits). Reported honestly for the date-key pair: deleting the out-of-range date rows alone does NOT equalise (it leaves sales rows whose date key then has no date row, which q2 still keeps); only the combined edit (those date rows plus the sales rows pointing to them) equalises. The read cause stands, with that wording. No cause changed; REFUTED = 18 and H* = 6 unchanged.
