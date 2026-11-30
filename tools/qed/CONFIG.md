# QED: E1 configuration

Status: **BUILT** (2026-11-28, WSL Ubuntu-24.04). The prover and the parser were both built from source.

## Prover
- Upstream: https://github.com/qed-solver/prover, commit `3b726208be843d59064c06d4c4353e783357dc33` (2026-11-07)
- License: MIT License ("Copyright (c) 2021 The QED Team")
- Build location: WSL `~/p10tools/qed-prover`. Toolchain from rustup (user-level, `~/.cargo`), default toolchain nightly: **rustc 1.102.0-nightly (6c709eb42 2026-11-25)**, cargo 1.102.0-nightly (ae8f06eb4 2026-11-21). Built with `cargo fetch` and then `nice -n 10 cargo build --release --offline -j 4`, using upstream `Cargo.lock`. The build succeeded with warnings only and needed no source changes.
- Binary: `target/release/qed-prover`, sha256 `7b8c2e0785b224d7c815c7f5ef3e502061dd15d51eceab70cb3108b7c719d3bf`
- Z3: **4.8.12** from apt (`z3 libz3-dev 4.8.12-3.1build1`), dynamically linked through the z3.rs fork (`wsx-ucb/z3.rs`, branch add-binding, rev 2551894, z3-sys 0.7.1). This differs from upstream: the Nix flake builds against Z3 4.12 from git. See the caveats below.
- cvc5: **1.1.2** from apt (`cvc5 1.1.2-1build1`), on PATH. libclang-dev 18 from apt.
- Settings: `QED_SMT_TIMEOUT` is left unset, so the upstream default of 10000 ms per SMT call applies. `RUST_LOG` is unset.

## Parser (SQL to JSON front-end)
- Upstream: https://github.com/qed-solver/parser, commit `684daf23e5c2595726d3411ff3dc04b1c38a4409` (2026-05-08)
- License: Apache License 2.0
- It requires Java **19** with `--enable-preview`. We used Eclipse Temurin **19.0.2+7**, taken from the Adoptium binary tarball and unpacked into `~/p10tools/jdk19` (user-level; the system JDK is not changed). Calcite core 1.35.0.
- Built with `./mvnw -B -DskipTests package`, which uses the Maven wrapper (takari 0.5.6). The only change was converting `mvnw` and `.mvn/wrapper/*.properties` from CRLF to LF line endings.
- Jar: `target/qed-parser-1.0-SNAPSHOT-jar-with-dependencies.jar`, sha256 `cb2d2ada9733ecb980b6fc4a77cafc2b15e8fc4b9ee5a740039c33ca8b745dc5`

## Invocation
`python3 e1/tools/qed/run_qed.py --pairs <jsonl> --out <results.jsonl> --timeout 60 [--limit N] [--resume] [--schema <ddl>] [--keep-dir <dir>]`

1. The wrapper writes `pair.sql`, which holds the schema DDL (CREATE statements only), then `q1;`, then `q2;`.
2. It runs `java19 --enable-preview --add-opens=java.base/java.lang.reflect=ALL-UNNAMED -jar parser.jar pair.sql`, which produces `pair.json`.
3. It runs `qed-prover pair.json`.

Both steps run under `nice -n 10` and share one 60 s wall-clock budget per pair. On timeout the wrapper sends SIGKILL to the process group.

- Schema: `e1/data/schema_tpcds_sqlsolver.sql`, keeping only the `CREATE TABLE` statements. The FK `ALTER TABLE ... FOREIGN KEY` statements are dropped because the parser rejects them, and QED does not support foreign keys anyway (upstream README). Primary keys are kept.
- SQL preprocessing is the same as for SQLSolver: comments stripped, query on one line, trailing `;` removed. There is no dialect translation.

## Verdict mapping
| Outcome | Wrapper verdict |
|---|---|
| Parser writes no JSON (parse or validation exception) | UNSUPPORTED |
| "Equivalence is provable" | EQ |
| "Equivalence is not provable" | UNKNOWN. QED is a prover only and never refutes, so it never emits NEQ. |
| Prover panic whose message matches not implemented, unsupported or todo | UNSUPPORTED |
| Any other panic, or a JSON parse error | ERROR |
| Wall-clock limit reached | TIMEOUT |

Extra output fields: `stage` (parser or prover), `qed_stats` (the raw Stats string), `population`.

## Validation of the build
- Upstream `tests/calcite/testAggregateJoinRemove1.json` came back "Equivalence is provable".
- The parser's `example.sql` produced JSON that was then proved.
- On upstream `tests/calcite/` (444 files), the run was cut at 160 s after 308 cases: 212 provable, 94 not provable, 1 panic. That ratio is consistent with the README's "~290 out of ~440 provable".

## Smoke results (e1/runs/smoke/)
| File | Verdicts | Per-pair time |
|---|---|---|
| `qed_eq_calib.jsonl` (first 5 rows, `EQ_calib_sqlsolver_tpcds`) | EQ 2, UNKNOWN 1, ERROR 2 | 1.9–8.5 s |
| `qed_unsafe_neq.jsonl` | UNSUPPORTED 4, UNKNOWN 1 | 1.0–4.7 s |
| `qed_hstar5.jsonl` | EQ 1, UNSUPPORTED 2, ERROR 2 | 1.1–5.4 s |

Front-end failures seen:
- `::` casts fail with `Encountered ":"`. These account for 5 of the 6 parser failures.
- `WITH ... AS MATERIALIZED` does not parse.

## Caveats
- **Z3 null-AST panics.** Four of the 15 smoke pairs ERROR with z3.rs panics:
  - `ast.rs:630 assertion failed: !ast.is_null()`
  - `ast.rs:236 unwrap on Err SortDiffers`
- These may come from the older Z3 4.8.12 (upstream uses 4.12), or they may be real QED gaps (decimal and real sorts). This has not been checked yet.
- The fix to try is rebuilding with z3.rs feature `static-link-z3` (it compiles Z3 from source and takes several split cargo calls), then re-running these pairs. Until then, keep ERROR as its own category in the analysis.
