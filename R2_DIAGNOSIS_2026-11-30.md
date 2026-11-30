# P10 E1 — R2 diagnosis (2026-11-30)

Scope: investor objections B2, B3, B5 (`investor_P10_post_E1_2026-11-30.md`). User approval 2026-11-30.
No pre-registered threshold or decision changed. The recall gate stays as pre-registered: union recall 25/88 = 0.2841 < 0.50 = FAIL.
Everything below that is not in the prereg is DIAGNOSTIC or EXPLORATORY and was declared in `DEVIATION_R2_2026-11-30.md` (commit 8c510a8a) and its addendum R2-A1 (commit 6de440ca) before it ran.
E1 raw outputs (`runs/**`, `analysis/classified_*`, `analysis/metrics.json`) were only read. Scripts: `scripts/r2_eq_diag.py`, `scripts/r2_eq_counterfactual.py`, `scripts/r2_x2_qed_synthetic.py`, `scripts/r2_x3_order_float_share.py`. Outputs: `analysis/r2_*.json`.
Deviation from the declared procedure: none in the analyses. Two small script edits after a first run, both recorded: X3 got a `basis` field (no change to categories or counts); the X2 generator first failed on a duplicate primary key and was fixed to emit unique (item, ticket) rows before any result was produced.

## Cause categories used (defined once)
- refuter bug: the tool's counterexample does not reproduce on PG16, or reproduces only through a tool-specific artifact.
- replay/DDL artifact: the difference comes from loading the counterexample (type width, precision, NOT NULL), not from the queries.
- ordering/float-only: same rows up to order, float rounding or column naming.
- rule bug in the gold label (dialect/translation): the pair text is the output of the rule engine (Calcite unparse) and differs on PostgreSQL through a translation choice (type, cast, projected column), while the engine's own semantics call it equal.
- genuinely non-equivalent, mislabelled: the two queries return different results on PostgreSQL by SQL semantics, independently of dialect typing.

## Item 1. The 7 EQ-calib pairs with a replay-confirmed counterexample (B2)

Both queries were run on the stored counterexample instances (LASSO under the true DDL; SQLWitness under the A2 repaired instance), with forward and reversed insertion order (all 7 pairs stable under reversal). Then a counterfactual edit of q2 was run on the same instances.

| pair | tool, instance | q1 output vs q2 output (evidence) | counterfactual (same instance) | verdict |
|---|---|---|---|---|
| sqs_tpcds_025 | LASSO 13 rows, SQLWitness 1 row | q2 has 6 columns, q1 has 5 (extra trailing column `CASE WHEN lochierarchy=0 THEN i_category END`, from `ORDER BY ... 6, 5`). SQLWitness: q1 `[NULL,NULL,NULL,2,1]`, q2 `[NULL,NULL,NULL,2,1,NULL]`. LASSO also shows tie rows in a different order (`special`/`well`, `mother`/`method`) | C1: q2 projected to 5 columns: multiset equal on both instances; ordered equal on SQLWitness, not on LASSO (rank ties) | rule bug in the gold label (extra projected sort key; arity differs). Not a refuter bug |
| sqs_tpcds_056 | LASSO 26 rows, SQLWitness 1 row | same extra 6th column (`ORDER BY LOCHIERARCHY DESC, 6, 5`); SQLWitness `[NULL,NULL,NULL,2,1]` vs `[...,NULL]` | C1: multiset equal both; ordered equal on SQLWitness, not LASSO (ties) | rule bug in the gold label (same mechanism) |
| sqs_tpcds_040 | LASSO 13 rows, SQLWitness 2 rows | q1 `Munoz, Amy` vs q2 `M, A`; SQLWitness `Jackson, default1` vs `J, d`. q2 uses `CAST(c_last_name AS CHAR)`, which PostgreSQL types as CHAR(1) | C2: `AS CHAR)` -> `AS VARCHAR)`: multiset and ordered equal on both instances | rule bug in the gold label (dialect: CHAR without length is CHAR(1) on PostgreSQL) |
| logos_dsb_query084 | LASSO 13 rows, SQLWitness 1 row | same pattern: `default1, ` vs `d, `, `Munoz, Amy` vs `M, A` | C2: equal on both instances | rule bug in the gold label (same dialect cause) |
| logos_dsb_query018 | LASSO 5 rows | `AVG(CAST(x AS DECIMAL(12,2)))` returns `6640.6666666666666667`; q2 `CAST(SUM/COUNT AS DECIMAL(12,2))` returns `6640.67`. Max absolute cell difference 0.00333; the other columns differ only in trailing zeros | C4: equal at absolute tolerance 0.01 (multiset and ordered) | numeric precision-only difference (float-class), caused by the rule engine's AVG decomposition with a DECIMAL(12,2) cast; replay is correct, the label is wrong at the exact-multiset level |
| sqs_tpcds_061 | LASSO 13 rows, SQLWitness 1 row | LASSO: `19763032.50` vs `19763033` (q2 casts the product to `DECIMAL(19, 0)`, which rounds). SQLWitness: q1 `NULL` vs q2 `0` in the last aggregate column on an empty join (q2 wraps `COALESCE(SUM(...),0)` outside the sum; SUM over empty input is NULL) | C3: `DECIMAL(19, 0)` -> `DECIMAL(19, 2)`: LASSO instance becomes equal; SQLWitness instance stays different | two causes: LASSO instance = rule bug in the gold label (value-changing cast); SQLWitness instance = genuinely non-equivalent on empty input |
| logos_dsb_query080 | SQLWitness 1 row | q1 `[NULL,NULL,NULL,NULL,NULL]` vs q2 `[NULL,NULL,NULL,0,NULL]` (`returns` column: `COALESCE(SUM("returns"),0)` vs plain `SUM`) | none run (single-row empty-input case; cause read from the outputs) | genuinely non-equivalent, mislabelled (empty-aggregate NULL vs 0) |

Tally over the 7 pairs: refuter bug 0; replay/DDL artifact 0 (every counterexample loads under the true DDL, SQLWitness ones after the declared A2 repair, and reproduces); gold-label dialect/translation artifact 5 (025, 056, 040, 084, plus the cast-driven half of 061); numeric precision-only 1 (018); genuinely non-equivalent mislabelled 2 (080 and the SQLWitness half of 061). Pairs 061 counts in two categories because its two refuters found two different causes; the pair-level count is 7.
Counts by pair, single cause where one exists: dialect/type translation 4 (025, 056, 040, 084), precision-only 1 (018), mixed 1 (061), genuine semantic 1 (080).

B2 status: CLOSED as a diagnosis. All 7 refuter outputs are correct on PostgreSQL 16. The 5.5 % (7/127, Wilson [2.7, 10.9]) are wrong EQ labels for PostgreSQL semantics, not refuter errors. The manuscript must describe EQ-calib as "rule-engine labels, 7 of 127 not PostgreSQL-equivalent", not as a clean equivalence set. Limit: the cause of 080 is read from outputs, without a counterfactual run.

## Item 2. The 2 NEQ-calib pairs PROVED by QED (B3)

SF10 itself is not available on this machine. The stored result text from the SQL-RewriteBench execution reports (commit 025cf3d8..., workbooks SHA256 in `analysis/r2_x3_order_float_share.json`, upstream repository now returns HTTP 404) was used; each cell is capped at 32,767 characters.

| pair | SF10 evidence | verdict |
|---|---|---|
| 1e74104077da (PG-AWARE-021, DSB) | Both results are complete (2 rows). Data rows identical in the same order: `Bad cards must make.,REGULAR,NY Metro,56,60,50,0,0` and `Conventional childr,REGULAR,NY Metro,124,132,109,0,0`. Only the first header differs (`substring` vs `w_warehouse_name_sub`). The benchmark's `result_equal_exact = False` comes from the column alias | QED is not unsound here. The pair is a header-only difference (alias). Closed |
| 7ba57dace24d (EQUIV-037, TPC-DS) | Both results have 1207 rows and both cells are cut at 32,767 characters, so a full multiset comparison is impossible. The visible prefixes are ordered differently (q1 by last name, q2 by ticket number). q1 sorts only inside a CTE, q2 has no ORDER BY. X2: both queries on 30 synthetic PG16 instances: multiset equal in 30/30 (19 non-empty), ordered equal in 13/30 (the 11 empty results plus 2 non-empty ones) | QED is not shown unsound. The difference is ordering-only; this is supported by the row counts, the query text and 30/30 synthetic multiset agreement, but it is not a proof on SF10 (truncated cell). Closed with that stated limit |

B3 status: CLOSED. Neither pair is evidence against QED soundness. PROVED counts from QED (77/623 in RC_all) stand. SOUNDNESS-CONFLICT stays 0.

## Item 3. Ordering/float share of the 88 NEQ-calib pairs (B5), EXPLORATORY

Classifier fixed in the deviation note before the run. Pair ids re-derived from the workbooks equal `data/unsafe_neq_calib.jsonl` exactly (88/88).

| category (SF10 stored results) | pairs | in recall numerator (replay-confirmed) |
|---|---|---|
| HEADER_ONLY (same ordered rows, column name differs) | 22 | 0 |
| FLOAT_ONLY (same ordered rows after rounding to 6 significant digits) | 4 | 0 |
| ORDER_ONLY (same multiset, different order) | 1 | 0 |
| ORDER_FLOAT | 0 | 0 |
| TRUNCATED (cell cut at 32,767 characters, row counts equal; undetermined) | 8 | 0 |
| CARDINALITY (row counts differ; real difference) | 14 | 6 |
| OTHER (rows differ; 5 of these also have a top-level LIMIT in both queries and could be tie effects) | 39 | 19 |
| total | 88 | 25 |

Shares: ordering/float/header only, lower bound 27/88 = 30.7 % (22 header + 4 float + 1 order). Strict ordering/float only, header excluded: 5/88 = 5.7 %. Upper bound if all 8 truncated pairs are also ordering-only: 35/88 = 39.8 %.

Exploratory recall (EXPLORATORY; the pre-registered gate value is 25/88 = 0.2841 and does not move):

| variant | k removed | recall A (numerator 25) | recall B (also removed from numerator) |
|---|---|---|---|
| pre-registered | 0 | 25/88 = 0.284 | same |
| strict ordering/float only (no header) | 5 | 25/83 = 0.301 | 25/83 (no overlap with the numerator) |
| lower bound (header + float + order) | 27 | 25/61 = 0.410 | 25/61 |
| upper bound (lower bound + 8 truncated) | 35 | 25/53 = 0.472 | 25/53 |
| needed to reach 0.50 | 38 | 25/50 | |

No removed pair is in the numerator, so variants A and B coincide. No variant reaches 0.50: the maximum removal in the declared classifier is 35, the minimum needed is 38. The gate FAIL therefore does not depend on the ordering/float question.
Disclosure of an extreme bound that is NOT adopted: if the 5 OTHER pairs flagged `limit_tie_possible` (three of them are in the numerator: bcdea1200343, 9ddb793df7bf, e901f263f409) were also counted as ties, k would be 40 and the recall 25/48 = 0.521 (variant B, removed from both: 22/48 = 0.458). These 5 pairs show differing values (20 or more differing rows after normalisation), not just boundary rows, so they stay in OTHER; the number is shown only because it shows how little the exploratory figure can carry. It cannot alter the gate.
Main finding for the manuscript: 22 of the 88 "UNSAFE" labels are column-alias differences only. The benchmark's exact-result check counts the header, so no refuter could or should confirm those pairs. This is a property of the label, not of the tools.

B5 status: CLOSED. The share is measured (lower 30.7 %, upper 39.8 %); the recall stays below 0.50 under every declared removal; LASSO timeouts remain a separate sensitivity question (R3), not needed for this objection.

## Summary
| objection | status | basis |
|---|---|---|
| B2 EQ-calib cleanliness | closed (diagnosis) | 7/7 refuter outputs correct on PG16; 0 refuter bugs; 4 dialect/type artifacts, 1 precision-only, 1 mixed, 1 genuine NULL-vs-0 |
| B3 QED soundness | closed | 1e741 header-only; 7ba57 ordering-only (truncated SF10 cell, 30/30 synthetic multiset agreement) |
| B5 ordering/float denominator | closed | 27 to 35 of 88 removable at most; recall 0.410 to 0.472, below 0.50; gate FAIL unchanged |
