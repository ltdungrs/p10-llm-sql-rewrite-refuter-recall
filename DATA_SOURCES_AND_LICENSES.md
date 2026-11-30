# Data sources and licences (checked 2026-11-30)

Licences were read from the GitHub licence API of each repository on 2026-11-30 (`https://api.github.com/repos/<owner>/<repo>/license`, HTTP 200, field `spdx_id`) unless stated otherwise.

## Third-party sources and what this package does with them

| Source | URL | Licence | In this package |
|---|---|---|---|
| SQL-RewriteBench execution reports (LLM-generated rewrites of TPC-DS and DSB queries, 8 workbooks) | arXiv 2607.09251v2; repository github.com/SQL-RewriteBench/benchmark at commit 025cf3d8086df2d45d000c65549e0cabe1499a34 (the repository URL returns HTTP 404 on 2026-11-30) | Code and metadata: Apache-2.0 as recorded in our pre-registration notes (read 2026-11-24, `THIRD_PARTY_NOTICES.md`). Rewrite text of the individual methods: no licence stated for the direct-LLM outputs; QUITE marked CC BY-NC-ND 4.0 on arXiv; LLM-R2 has no top-level licence. Cannot be re-fetched now (404). | NOT redistributed. The four pair files carry every field except `q1` and `q2`; those two fields are replaced by `q1_sha256` and `q2_sha256` (SHA256 of the UTF-8 field as stored) and by the booleans `q1_has_materialized` and `q2_has_materialized` (the only property of the SQL text that `make_generated.py` reads). |
| SQLSolver rule pairs (`sqlsolver_benchmarks/data/rules.tpcds.calcite.txt`, 90 pairs) | https://github.com/SJTU-IPADS/SQLSolver | Apache-2.0 | Redistributed in `data/eq_calib_pairs.jsonl` (population EQ_calib_sqlsolver_tpcds). |
| Logos R-Bot DSB pairs (`logos_core/data/rbot/dsb/query*`, 37 pairs) | https://github.com/WindOctober/Logos | MIT | Redistributed in `data/eq_calib_pairs.jsonl` (population EQ_calib_logos_rbot_dsb). |
| DSB benchmark queries (basis of the Logos pairs and of the DSB part of the rewrite populations) | https://github.com/microsoft/dsb | MIT | Only inside the 37 Logos pairs above. |
| TPC-DS DDL (`schema_tpcds_sqlsolver.sql`) and the DSB DDL as shipped with Logos (`schema_dsb_logos.sql`) | files from SQLSolver and Logos | The TPC-DS file carries the TPC "Legal Notice" ("The TPC reserves all right, title, and interest to the Work"); the TPC EULA terms were not reviewed. The DSB file derives from the TPC-DS schema. | NOT redistributed (unclear). Obtain them from the upstream repositories; their SHA256 (as staged by us, LF) are in `data/ORIGINAL_FILE_SHA256.json`. |
| Evaluated tools (not redistributed; pinned by commit in `tools/*/CONFIG.md`) | LASSO https://github.com/xdata-lasso/lasso (Apache-2.0); SQLWitness https://github.com/wanteatfruit/SQLWitness (Apache-2.0, per our CONFIG.md); QED prover https://github.com/qed-solver/prover (MIT) and parser https://github.com/qed-solver/parser (Apache-2.0); SQLSolver (Apache-2.0) | as listed | Wrappers and driver code written by us only. |

## Files that were removed on purpose
- `data/norm/*.jsonl`: derived by `tools/common/normalize.py`, regenerate them.
- `data/schema_tpcds_sqlsolver.sql`, `data/schema_dsb_logos.sql`: see above.
- `runs/smoke/_repeat_pair_bcdea1200343.jsonl`: held the full SQL of one LLM rewrite pair; its verdict files stay.
- 16 `msg` fields in `runs/*/sqlwitness*.jsonl` (a truncated tool message that quoted up to about 100 characters of rewrite SQL) were replaced by a fixed redaction string; no verdict or classification reads the field.
- `manuscript/sections`, `manuscript/refs`, `manuscript/build.py`, `manuscript/submission_meta.json`: manuscript sources (submission metadata holds private contact data) are not part of the replication package.

## What can and cannot be re-run from this package
- Re-run `analysis/classify.py` (pair files without SQL text are enough): yes.
- Re-run `scripts/replay_all.py`, `scripts/run_all.py` and the tool wrappers: needs the SQL text. Obtain the SQL-RewriteBench workbooks at the pinned commit (currently not fetchable), run `scripts/extract_pairs.py` and check each pair's `q1_sha256`/`q2_sha256`; then `tools/common/normalize.py`.
