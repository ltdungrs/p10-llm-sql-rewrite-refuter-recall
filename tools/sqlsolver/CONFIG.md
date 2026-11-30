# SQLSolver: E1 configuration

Status: **BUILT** (2026-11-28, WSL Ubuntu-24.04)

- Upstream: https://github.com/SJTU-IPADS/SQLSolver, commit `dcc2a91d8971a4c4d30b055f99d7d8428a1b754b` (2025-11-22), project version v1.1.0
- License: Apache License 2.0
- Build location: WSL `~/p10tools/sqlsolver` (copied from the scratch clone). Built with the repo's `./gradlew` (the wrapper pins Gradle **7.4**, not the 7.3.3 the README names): `./gradlew --no-daemon --max-workers=4 compileJava`, then `--offline fatJar`. The only change was converting `gradlew` from CRLF to LF line endings. No source changes.
- Jar: `build/libs/sqlsolver-v1.1.0.jar`, sha256 `2ebb6f15c8a567d962948bb74d0fbd097408a49bffb7b60517021a1bea7a86c3`
- Java: OpenJDK 17.0.21.1 (apt). Z3: the bundled `lib/libz3.so` and `lib/libz3java.so`, plus `z3-4.13.0.jar`. The strings in `libz3.so` report **Z3 4.13.0.0**, while the README says 4.8.9. ANTLR 4.8 (bundled). Calcite core 1.36.0.
- Python: 3.12.3

## Invocation
`python3 e1/tools/sqlsolver/run_sqlsolver.py --pairs <jsonl> --out <results.jsonl> --timeout 60 [--limit N] [--resume] [--neq-mode unknown|raw] [--schema <ddl>]`

- Each pair gets its own JVM (`nice -n 10 java -Xmx4g -Djava.library.path=lib -cp sqlsolver.jar:driver SqlSolverDriver q1 q2 schema`), with cwd set to `~/p10tools/sqlsolver` so that `sqlsolver.properties` is loaded (`sqlsolver.z3.timeout = 10000` ms per Z3 call, the upstream default file).
- The wall-clock limit covers the whole pair, JVM start included. On timeout the wrapper sends SIGKILL to the process group, and the pair gets TIMEOUT.
- `SqlSolverDriver.java` is our code, compiled into `~/p10tools/sqlsolver/driver` with `javac -cp <jar>`. It does two things:
  1. It reproduces SQLSolver's own front-end steps (`parsePreprocess`, then Calcite parse, validate and rel) to report `DIAG q1/q2 OK|PREPROCESS_FAIL|PARSE_FAIL|VALIDATE_FAIL|PLAN_FAIL <msg>`.
  2. It calls the upstream `Verification.verify(List, List, schema)`, the same path as the upstream CLI `Entry` with no internal timeout, and prints `RESULT <EQ|NEQ|UNKNOWN|TIMEOUT>`.
- Schema: `e1/data/schema_tpcds_sqlsolver.sql`, byte-identical to upstream `sqlsolver_data/schemas/tpcds.base.schema.sql`. It includes the FK `ALTER TABLE` statements. The same schema is used for the tpcds, tpcds_sf10 and dsb pairs.
- SQL preprocessing in the wrapper: `--` and `/* */` comments are stripped (respecting quotes), the query is collapsed to one line, and trailing `;` is removed. Nothing else is rewritten, so there is no dialect translation.

## Verdict mapping
| Tool result | Wrapper verdict |
|---|---|
| EQ | EQ |
| UNKNOWN, with a front-end DIAG failure on either query | UNSUPPORTED |
| UNKNOWN, with both queries parsed | UNKNOWN |
| TIMEOUT from the tool, or killed at the wall clock | TIMEOUT |
| NEQ | **UNKNOWN** by default (`--neq-mode unknown`) |
| No RESULT line, or an exception | ERROR |

Why NEQ is mapped to UNKNOWN by default: the upstream README says "SQLSolver may output NEQ or UNKNOWN for some equivalent query pairs". The code returns NEQ heuristically in some places, for example `SqlSolver.java:122` ("the result is perceived as NEQ") and `LogicProver` "fast rejected". So a SQLSolver NEQ is not a sound refutation, and it never comes with a counterexample. The raw tool verdict is always kept in `raw_verdict`. `--neq-mode raw` passes it through.

Extra output fields: `raw_verdict`, `frontend_fail` (the list of DIAG failures), `population`.

## Validation of the build
- The first 20 pairs of upstream `sqlsolver_data/calcite/calcite_tests` returned **20/20 EQ** in about 10 s total.
- Upstream `rules.tpcds.calcite.txt` pair 1 (= `sqs_tpcds_001`), run through the upstream CLI jar with no limit, did not finish within 160 s. The tpcds TIMEOUTs at 60 s are therefore real tool behaviour, not a build defect.

## Smoke results (e1/runs/smoke/)
| File | Verdicts | Per-pair time |
|---|---|---|
| `sqlsolver_eq_calib.jsonl` (first 5 rows, all `EQ_calib_sqlsolver_tpcds`) | EQ 1, TIMEOUT 4 | 8.0–60.3 s |
| `sqlsolver_unsafe_neq.jsonl` | UNSUPPORTED 4, TIMEOUT 1 | 4.5–60.1 s |
| `sqlsolver_hstar5.jsonl` | UNSUPPORTED 2, UNKNOWN 1, TIMEOUT 2 | 5.8–60.1 s |

Front-end failures seen on PostgreSQL-dialect queries (Calcite Babel parser in SQLSolver's configuration):
- `x::type` casts fail with "Invalid number of arguments to function '::'".
- Double-quoted aliases (`as "30 days"`) fail with "Expecting alias, found character literal".
- PostgreSQL interval literals (`interval '30 day'`) do not parse.
- `WITH x AS MATERIALIZED (...)` does not parse.

JVM start plus Calcite setup costs about 4–6 s of every pair.
