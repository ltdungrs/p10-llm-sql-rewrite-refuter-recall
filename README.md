# Replication package: prover coverage and refuter recall on LLM-generated SQL rewrites

Title of the paper: *Prover Coverage and Refuter Recall on LLM-Generated SQL Rewrites: A Replay-Checked Measurement Study* (under review; the final reference is added after acceptance).

Authors (in order of the paper): Dung Le Trung (corresponding), Dat Lam Quoc, Truong Nguyen Xuan, Quang Le Nhut Thanh, Trung Lam Van, Loi Truong Nguyen Thang. All: FPT School of Business and Technology (FSB), FPT University, Ho Chi Minh City, Vietnam. Contact through the corresponding author named on the paper.

The study applies two formal provers (QED, SQLSolver) and three counterexample-based refuters (SQLWitness, in three configurations, and LASSO) to LLM-generated rewrites of TPC-DS and DSB queries that already passed an execution-equality gate, and replays every reported counterexample on PostgreSQL 16 under the true DDL. All pre-registration, deviation and result notes are in the top-level `.md` files.

## Layout
- `PLAN_E1_PREREG_2026-11-28.md`: pre-registered plan (with its addenda). `DEVIATION_R2_2026-11-30.md`, `DEVIATION_X4_2026-11-30.md`: declared deviations. `E1_RESULTS_2026-11-30.md`, `R2_DIAGNOSIS_2026-11-30.md`: result and diagnosis notes.
- `data/`: pair files. `eq_calib_pairs.jsonl` is complete (127 third-party calibration pairs, upstream licences). `hstar_pairs.jsonl`, `rc_all_pairs.jsonl`, `rc_rest_pairs.jsonl`, `unsafe_neq_calib.jsonl` carry all fields except the SQL text, which is replaced by `q1_sha256` / `q2_sha256` (see `DATA_SOURCES_AND_LICENSES.md` for why). `ORIGINAL_FILE_SHA256.json` holds the SHA256 of the original files before stripping and of the two DDL files that are not redistributed.
- `runs/`: per-population, per-tool result files (`<pop>/<tool>.jsonl`, plus `_replay`, `_replay_widened`, `_replay_repaired` files), the driver and replay logs, and `smoke/` smoke-test evidence. `runs/run_all_log_2026-11-28_30.txt` is the main run log (it was `run_all.log`).
- `tools/`: our wrappers and configuration notes per tool (`CONFIG.md`), including pinned upstream commits. The upstream tools themselves are not included.
- `scripts/`: extraction, driver, replay and diagnostic scripts. `scripts/make_release_staging.py` built the first staging tree of this package; the final package was then reduced as described in `DATA_SOURCES_AND_LICENSES.md`, so its dry-run output `runs/release_dryrun_stdout_2026-11-30.txt` reports the pre-reduction file count.
- `analysis/`: `classify.py` (classification and metrics), its outputs (`metrics.json`, `classified_*.jsonl`) and the diagnostic outputs for the declared deviations.
- `manuscript/generated/`: tables, figures and `numbers.json` produced from `analysis/metrics.json` by `make_generated.py`. No number in the paper is typed by hand. In this release copy two lines of `make_generated.py` read the precomputed `q*_has_materialized` flags instead of the SQL text (output identical to the paper build).
- `SHA256SUMS.txt`: the single manifest of every file in this repository except itself.

## Release history
- v1.0.0 (2026-11-30): first public release (commit 04d9424, tag v1.0.0, unchanged).
- v1.1.0 (2026-12-01): adds the counterfactual round for the 11 pairs of the cause table (`scripts/x4_counterfactual.py`, `analysis/x4_counterfactual_2026-12-01.json`), the re-read of those causes (`scripts/x4_addendum_causes.py`, `analysis/x4_addendum_checks_2026-12-01.json`, `analysis/x4_rc_causes.json`, with the first-pass file kept as `analysis/x4_rc_causes_v1_2026-11-30.json`), addenda X4-A1 and X4-A2 in `DEVIATION_X4_2026-11-30.md`, and the updated generator `manuscript/generated/make_generated.py` with the regenerated Table 3, Table 6 and Figure 2 (both orders on one shared time axis). Both new scripts read the SQL text of the pair files and need PostgreSQL 16 with the true DDL; as with the tool drivers they cannot run on the stripped pair files of this package. Their outputs are shipped.

## Verify the package
```
sha256sum -c SHA256SUMS.txt
```
Expected: every line `OK`, nothing missing. Files are stored with LF line endings; clone with `git -c core.autocrlf=false clone ...` on Windows.

## Re-run the classification (no tool, no PostgreSQL needed)
```
cp -r . ../rerun && cd ../rerun
python -I analysis/classify.py "$(pwd)"
diff analysis/metrics.json ../<original clone>/analysis/metrics.json
python -I manuscript/generated/make_generated.py
```
This recomputes the verdict states, cluster bootstrap intervals (seed 20261128) and metrics from `runs/` and the pair files.

## Re-run the tools (needs the SQL text)
1. Obtain the SQL-RewriteBench execution reports at commit `025cf3d8086df2d45d000c65549e0cabe1499a34` (the repository URL returned HTTP 404 on 2026-11-30; the paper cites arXiv 2607.09251v2). Their workbook hashes are in `analysis/r2_x3_order_float_share.json`.
2. `python -I scripts/extract_pairs.py <reports dir> data` and `python -I scripts/extract_eqcalib.py <dir with SQLSolver and Logos clones> data`; compare `q1_sha256`/`q2_sha256` with the shipped pair files.
3. `python -I tools/common/normalize.py <in.jsonl> <out.jsonl>` for the prover input; obtain the TPC-DS and DSB DDL from the SQLSolver and Logos repositories (hashes in `data/ORIGINAL_FILE_SHA256.json`).
4. Build the five tools as described in `tools/*/CONFIG.md`, then `python -I scripts/run_all.py` and `python -I scripts/replay_all.py <pops>` (these drivers contain the author's WSL paths in `WE1`; adjust them).

## Environment and tool versions (details in `tools/*/CONFIG.md`)
- OS: Windows 11 host, WSL2 Ubuntu 24.04; PostgreSQL 16.15; Python 3.12.3; psycopg2 2.9.9 (replay).
- QED prover: github.com/qed-solver/prover commit `3b726208be843d59064c06d4c4353e783357dc33`; parser commit `684daf23e5c2595726d3411ff3dc04b1c38a4409` (Java 19.0.2+7); Z3 4.8.12.
- SQLSolver: github.com/SJTU-IPADS/SQLSolver commit `dcc2a91d8971a4c4d30b055f99d7d8428a1b754b` (v1.1.0), OpenJDK 17.0.21.1, Z3 4.13.0.
- SQLWitness: github.com/wanteatfruit/SQLWitness commit `bab13266a12694e890d9f85033a396b7d92641c4` (sqlwitness 0.1.0, sqlglot 23.12.1).
- LASSO: github.com/xdata-lasso/lasso commit `f14b283e84845f985fe7e0cd4e82d0cff325c629`.

## Known caveats
- Heading of Addendum A2 in the pre-registration says 11:30 while its commit in the project history is stamped 11:18:57; the file is kept unchanged.
- The two old per-directory manifests of the project history are replaced here by the single `SHA256SUMS.txt`.

## Licence
Code: Apache License 2.0 (`LICENSE`). Our data: CC BY 4.0 (`LICENSE-DATA.md`). Third-party data keeps its upstream licence (`DATA_SOURCES_AND_LICENSES.md`).
