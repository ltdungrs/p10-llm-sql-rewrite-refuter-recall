# P10 E1 — R2 diagnosis: dated deviation / exploratory note (2026-11-30, committed BEFORE any R2 analysis is run)

Authority: user approval 2026-11-30 ("làm nốt p10 đi"), investor objections B2, B3, B5 (`investor_P10_post_E1_2026-11-30.md`).
Nothing here changes a pre-registered threshold, rule or decision. The recall gate (union recall 25/88 = 0.2841 vs 0.50 = FAIL) stays exactly as pre-registered.
E1 raw outputs (`runs/**`, `analysis/classified_*`, `analysis/metrics.json`) are read-only inputs and are not modified. New files only.

## What is NOT in the prereg and is therefore labelled here

| id | Analysis | Status | Why it is not in the prereg |
|---|---|---|---|
| X1 | Per-pair diagnosis of the 7 EQ-calib pairs with a replay-confirmed counterexample (prereg section 5 says "report, do not remove"; per-pair cause was left open) | DIAGNOSTIC, extends section 5 | needs a new script `scripts/r2_eq_diag.py` that prints both result sets |
| X2 | SF10 diagnosis of the 2 NEQ-calib pairs PROVED by QED | DIAGNOSTIC | uses the stored SF10 result text of the benchmark reports (no SF10 database exists on this machine) plus a synthetic-instance bag comparison |
| X3 | Share of the 88 NEQ-calib pairs whose SF10 difference is only ordering/float/header (prereg section 5 "recorded separately") and the recall with those pairs removed from the denominator | EXPLORATORY; the classifier is defined below before it is run | the prereg says "record separately" but fixes no detector |

## X3 classifier (fixed here, before running)

Input: the `benchmark_sql_result` and `rewritten_sql_result` text cells and the two row counts of the original execution-report workbook (SQL-RewriteBench commit 025cf3d8..., the same 8 LLM-method workbooks used by `scripts/extract_pairs.py`). The 88 pair ids are re-derived with the identical rule (sha1 of normalised q1||q2, first occurrence) and must equal `data/unsafe_neq_calib.jsonl` exactly, else the analysis stops. The workbooks are the earlier-session download (the upstream repository now returns HTTP 404, so they cannot be re-fetched); their SHA256 is recorded in the output.
Cells are CSV text. Excel limits a cell to 32,767 characters, so a result of length >= 32,767 is TRUNCATED and cannot be compared completely.

Categories, applied in this order, per pair:
1. CARDINALITY: the two stored row counts differ -> real difference.
2. TRUNCATED: either cell has length >= 32,767 -> UNDETERMINED from data. Reported as its own bucket, never counted as ordering/float. A structural hint (q1 and q2 identical after deleting the top-level ORDER BY) is recorded as secondary evidence only.
3. Otherwise parse both with `csv`, compare data rows after stripping cell whitespace (CHAR padding). Numeric-looking cells are compared as Decimal rounded to 6 significant digits.
   - HEADER_ONLY: ordered data rows equal, headers differ (alias difference).
   - FLOAT_ONLY: ordered rows equal under the numeric tolerance, not equal as exact strings.
   - ORDER_ONLY: multisets equal as exact strings, ordered lists differ.
   - ORDER_FLOAT: multisets equal only under the numeric tolerance, ordered lists differ.
   - OTHER: anything else, flagged `limit_tie_possible` when both queries have a top-level LIMIT (the cut-off rows may differ through ties); this flag does NOT move a pair into the ordering/float share.
Headline share: lower bound = (HEADER_ONLY + FLOAT_ONLY + ORDER_ONLY + ORDER_FLOAT) / 88; upper bound = lower bound + TRUNCATED, where TRUNCATED pairs with the structural hint only are listed separately.

Exploratory recall (always reported next to the pre-registered 25/88 = 0.2841, and labelled EXPLORATORY):
- variant A: numerator 25 kept, denominator 88 - k (the form requested);
- variant B: pairs in the numerator that are also in the removed set are removed from both (numerator 25 - m, denominator 88 - k).
k is shown for the lower bound, the upper bound and the lower bound plus structural-hint pairs. None of these numbers can reopen the gate.

## X2 synthetic-instance check (fixed here, before running)

For 7ba57dace24d only: both queries are run on PostgreSQL 16 on small synthetic TPC-DS instances (tables store_sales, date_dim, store, household_demographics, customer), 30 seeds, built by a seeded generator whose values are drawn so that the filter predicates are satisfied for a random subset of rows, with duplicate tickets and ties. The comparison is multiset equality and ordered equality. This is supporting evidence about soundness, not a proof; the verdict wording will say so. Pair 1e74104077da is decided from the complete stored 2-row results.

## X1 procedure (fixed here, before running)

`scripts/r2_eq_diag.py` loads, for each of the 7 pairs, every replay-confirmed counterexample (LASSO under the true DDL, SQLWitness under the repaired instance), runs q1 and q2 on PG16 with the existing `replay_pg` functions, and prints the inserted rows, both outputs, and a diff classification (equal multiset / float-tolerance-only / order-only / real). It also runs the same instance with reversed insertion order. Causes are assigned from this evidence together with the query text, using the categories requested: refuter bug, replay/DDL artifact, ordering/float-only, rule bug in the gold label, genuinely non-equivalent pair mislabelled equivalent. If the evidence does not decide a pair, the verdict is "undetermined" with the reason.

Resource rule: one process at a time, `nice -n 19`, PostgreSQL local socket only, no tool re-run, no network. H30 quantization is running on this machine and is not touched.

## Addendum R2-A1 (2026-11-30, after the X3 run and the first X1 run, BEFORE the counterfactual run)

Trigger: `analysis/r2_x3_order_float_share.json` and `analysis/r2_eq_diag.json` exist; X3 was run exactly as defined above (a `basis` field was added to its output after the first run, with no change to categories or counts). X1 showed that the q2 text of the 7 EQ-calib pairs has visible translation features (extra projected column, `CAST(x AS CHAR)`, `DECIMAL(19, 0)` cast, `AVG` rewritten as a `DECIMAL(12, 2)` division). To test whether each feature is the cause, `scripts/r2_eq_counterfactual.py` re-runs q1 and an edited q2 on the SAME confirmed counterexample instances (DIAGNOSTIC, no tool re-run, no stored result is changed):
- C1 (sqs_tpcds_025, sqs_tpcds_056): compare q1 with q2 projected to q1's column count (multiset and ordered).
- C2 (sqs_tpcds_040, logos_dsb_query084): replace `AS CHAR)` by `AS VARCHAR)` in q2 and compare.
- C3 (sqs_tpcds_061): replace `DECIMAL(19, 0)` by `DECIMAL(19, 2)` in q2 and compare.
- C4 (logos_dsb_query018): compare with an absolute tolerance of 0.01 and report the maximum absolute cell difference.
- C5 (sqs_tpcds_061 SQLWitness, logos_dsb_query080 SQLWitness): none (the instance is a single row and the difference is NULL versus 0 on an empty aggregate; explained from the printed outputs).
The edit is a diagnostic edit of the pair text; it is never used to change a pair's classification in `analysis/classified_*`.
