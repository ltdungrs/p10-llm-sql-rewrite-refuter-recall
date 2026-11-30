# P10 / feature_043 — E1 PLAN + PRE-REGISTRATION (khóa trước pilot) — 2026-11-28

> Lệnh user 2026-11-28: "cho phép thực hiện p10, hoàn thành thì viết manuscript luôn cho tôi". Phạm vi: CHỈ P10.
> Phần cứng: laptop Máy 1 (i7-9750H, 32 GB, Windows 11) + WSL2 Ubuntu-24.04; 0 VND.
> File này được commit TRƯỚC khi chạy bất kỳ công cụ nào trên cặp truy vấn (dấu thời gian commit = bằng chứng pre-registration, O4).
> Số đếm dân số: `data/extract_stdout.txt` (script `scripts/extract_pairs.py`). Không có số nào trong file này được nhẩm.

```
E1 COMPONENT TREE MAP                                                     [  5% / 100% ]
├── ✅ PREREG   file này, commit trước pilot                                              5%
├── ⬜ DATA     H* + RC_all + NEQ-calib + EQ-calib ở JSONL, sha256                        10%
├── ⬜ TOOLS    SQLSolver 8 · QED 8 · SQLWitness 8 · LASSO 8 (build hoặc ghi giới hạn)     32%
├── ⬜ RUNS     calib + H* + RC_all, mỗi cặp × mỗi công cụ, timeout cố định, checkpoint    20%
├── ⬜ ANALYSIS phân loại 3 trạng thái, replay PG, refute-first vs prove-first, E2         10%
├── ⬜ MANUSCRIPT Markdown → PDF, bảng/hình sinh bằng script, P-Writer + P-Auditor          15%
├── ⬜ PUBLISH  GitHub công khai (tôn trọng giấy phép bên thứ ba), URL + SHA               5%
└── ⬜ INVESTOR final pass + sửa                                                           3%
```

## 1. Câu hỏi (đã thu hẹp theo O1)

RQ1. Trong các rewrite do LLM sinh ra đã QUA cổng kiểm thực thi (kết quả khớp chính xác trên TPC-DS SF10 / DSB), sau khi trừ phần
union prover (SQLSolver, QED) chứng minh được, bao nhiêu cặp được union refuter (SQLWitness, LASSO) bác bỏ bằng phản ví dụ
chạy lại được trên PostgreSQL?
RQ2. Trên cùng các cặp, thứ tự refute-first và prove-first khác nhau bao nhiêu về thời gian máy và độ phủ theo ngân sách?
RQ3 (E2, phụ). LASSO và SQLWitness so với nhau thế nào (recall trên NEQ-calib, chồng lấn tập bác bỏ, thời gian)?

Novelty (O1, KHÔNG dùng chữ "đầu tiên"): GenRewrite v3 (arXiv 2403.09060v3) đã phân loại equivalent/inequivalent/undetermined cho
rewrite LLM TPC-DS bằng SQLSolver + tester SlabCity; EquiTrace / CIDR 2026 để phần chưa chứng minh ở trạng thái UNKNOWN.
Delta của E1: (i) đo phần DƯ sau cổng thực thi + union prover, (ii) bằng hai refuter 2026 có hiệu chuẩn recall cùng lược đồ,
(iii) đo chi phí hai thứ tự trên cùng cặp. GenRewrite là baseline quy trình bắt buộc trong related work.

## 2. Dân số (pre-registered)

| id | Nội dung | Cặp | Cụm (case_name) | Vai trò |
|---|---|---|---|---|
| H* | LLM rewrite, kết quả khớp, cgoq ∈ {PERFORMANCE_GAIN, SIMPLIFICATION_GAIN}, ≥ 2 dòng | 102 | 35 | Dân số chính |
| RC_all | mọi LLM rewrite kết quả khớp (⊇ H*) | 623 | 178 | Dân số mở rộng (báo riêng, kể cả phân tầng ≤ 1 dòng) |
| NEQ-calib | LLM rewrite UNSAFE (kết quả KHÁC trên SF10) | 88 | 67 | Hiệu chuẩn recall refuter (O3) |
| EQ-calib | SQLSolver TPC-DS (luật Calcite) 90 + Logos R-Bot DSB 37 | 127 | — | Kiểm refuter không bác cặp EQ theo luật; KHÔNG thuộc quần thể LLM (O4) |

## 3. Quy tắc phân loại (cố định trước)

- REFUTED: ít nhất một refuter trả phản ví dụ VÀ phản ví dụ đó, nạp vào PostgreSQL 16 với đúng DDL, cho hai multiset kết quả khác
  nhau (so sánh multiset; nếu truy vấn có ORDER BY + LIMIT thì chỉ so khi thứ tự toàn phần xác định — trường hợp còn lại ghi
  "REFUTED-unstable" và KHÔNG đếm vào REFUTED).
- PROVED: ít nhất một prover trả EQ.
- PROVED ∧ REFUTED: ghi "SOUNDNESS-CONFLICT", báo riêng, không gộp.
- UNRESOLVED: còn lại (gồm UNSUPPORTED / ERROR / TIMEOUT của mọi công cụ).
- Ngân sách: 60 s / cặp / công cụ (giống SQLWitness), một tiến trình tại một thời điểm, ưu tiên thấp (nice 10).

## 4. Dự kiến N và ngưỡng (O4) — khai TRƯỚC khi chạy

- Tham chiếu công bố: SQLSolver chứng minh 14/180 = 7,8 % cặp tham chiếu RewriteBench; union 3 prover EquiTrace 114/240 = 47,5 %;
  CIDR 2026: checker SMT chứng minh 0 rewrite LLM TPC-DS. Union SQLSolver+QED (không có EquiTrace) dự kiến 5–40 % H*.
- Dự kiến UNRESOLVED-sau-prover trên H*: 61–97 cặp; cụm còn ≥ 1 cặp UNRESOLVED: 25–35 / 35.
- Ngưỡng tối thiểu để báo tỉ lệ ở mức cụm cho H*: ≥ 20 cụm UNRESOLVED-sau-prover. Dưới ngưỡng → chỉ báo mô tả, dùng RC_all làm dân số chính.
- Dự kiến REFUTED trong phần dư: 0–20 % (không có số công bố trên đúng quần thể này; khoảng rộng là trung thực).

## 5. Diễn giải kết quả âm (O3) — khai TRƯỚC

- Số REFUTED là CẬN DƯỚI của tỉ lệ bất tương đương. "Không bác được" KHÔNG phải cận trên, KHÔNG là bằng chứng tương đương.
- Go/no-go hiệu chuẩn: recall union refuter trên NEQ-calib ≥ 0,50 (theo cặp) thì một tỉ lệ REFUTED thấp trên H* mới được gọi là
  "thông tin"; nếu < 0,50, kết quả âm chỉ được viết là "refuter hiện có không phân biệt được trên lược đồ này", không suy diễn.
- Lưu ý đã biết: một số cặp NEQ-calib có thể lệch do thứ tự/số thực (không phải bất tương đương ngữ nghĩa) — sẽ ghi tỉ lệ này riêng.
- EQ-calib: mọi phản ví dụ trên EQ-calib phải được replay; replay khớp = lỗi refuter (báo), replay lệch = lỗi luật (báo), không loại bỏ.

## 6. Dừng / giới hạn

- Mỗi công cụ tối đa 3 lần build lỗi giống nhau → ghi giới hạn, KHÔNG giả kết quả. Không refuter nào chạy → dừng E1, báo user.
- Ổ C: kiểm trước khi cài; ưu tiên WSL2 (không Docker Desktop). Không tiền, không cài hệ thống Windows.
- Kết quả rỗng làm bài báo không bảo vệ được → DỪNG trước khi viết, hỏi user (lệnh user mục 5).
- Không gửi thư EquiTrace (việc của user, NEEDS_USER).

## 7. Venue

Chuỗi ngoại lệ Q3/Q4 của user cho P10 (investor_P10_venues_Q4.md): Programming and Computer Software (Q4) / e-Informatica (Q3) /
IJSEKE (Q3). Chọn sau khi có kết quả, kiểm lại author guidelines trực tiếp, ghi ngoại lệ vào venue lock. Không viết "Q1 level".

## 8. Prior-art (cập nhật 2026-11-28)

arXiv (4 truy vấn, HTTP 200, sắp theo ngày nộp): không có bài mới sau 2026-11-25 ngoài các bài đã biết (SQLution 2611.28516,
EquiTrace, SQLWitness, Cohen) → `evidence/rescoop_2026-11-28/arxiv_recent_stdout.txt`. DBLP (HTTP 500 / trang lỗi) và
Semantic Scholar (HTTP 429) bị chặn → chân DBLP/Scholar vẫn PENDING-SCOOP; user đã quyết định chạy tiếp (lệnh 2026-11-28).

## Addendum A1 (2026-11-28, after smoke tests, BEFORE any full-population run)

Triggered by `tools/*/CONFIG.md` and `runs/smoke/`. Each item below is a decision taken before seeing any full-run result.
- A1.1 Prover input normalization (`tools/common/normalize.py`, rules N1–N4: strip `AS [NOT] MATERIALIZED` CTE hints, `x::t` → CAST,
  `interval 'N unit'` → `INTERVAL 'N' UNIT`, trailing `;`). It is applied identically to q1/q2, for provers only. Refuters and the PG
  replay use the original SQL. Reason: 67/204 H* queries carry the PG-only MATERIALIZED hint, which both prover front-ends reject.
- A1.2 SQLSolver NEQ is mapped to UNKNOWN (the README warns that NEQ is heuristic). Provers contribute EQ only.
- A1.3 A counterexample whose rows violate the true DDL (char width, numeric precision) is REPLAY_ERROR and is NOT counted as REFUTED.
  Replay with widened types (`--ddl-mode widened`) is reported as a diagnostic column only. ERROR_ASYMMETRIC (one query raises a
  runtime error and the other does not) is reported separately and is NOT counted as REFUTED. Only replay == CONFIRMED counts.
- A1.4 SQLWitness is nondeterministic (one smoke pair: NEQ in 3/6 identical runs). Budget allows 3 independent runs (its paper uses 10)
  on H* and NEQ-calib, and 1 run on EQ-calib and RC_rest. The union over runs counts. Per-run recall is also reported.
- A1.5 LASSO = GitHub xdata-lasso/lasso f14b283 (Apache-2.0). The GitLab snapshot 2d1ade3 has no LICENSE. LASSO is pure Python, with
  no LLM at run time.
- A1.6 Run order (one process at a time): NEQ-calib → H* → EQ-calib → RC_rest (RC_all = H* ∪ RC_rest). Within each population the
  tool order is QED, SQLSolver, SQLWitness ×runs, LASSO. Each wrapper has a hard kill at about 80 s, so a tool's 60 s budget may be overrun.

## Addendum A2 (2026-11-28 11:30 +07, after NEQ-calib run 1 replay, BEFORE any H*/EQ-calib/RC refuter result exists)

Trigger: `runs/neq_calib/sqlwitness_replay.jsonl`. All 16 SQLWitness counterexamples are REPLAY_ERROR under the true DDL, because
SQLWitness creates char columns as VARCHAR(256) and decimal as FLOAT. Under widened types 15/16 confirm. Counting only true-DDL replay would
measure the tool's type handling, not whether a schema-valid counterexample exists.
- A2.1 New replay mode `repaired` (`tools/replay/replay_pg.py::repair_tables`). Every value is mapped into its column domain: char/varchar(n)
  values are truncated to n characters, decimal(p,s) values are rounded and clamped, and int values are clamped to int32. NOT NULL columns that are missing or NULL get a type default
  ('0', 0, 2000-01-01). The repaired instance
  is loaded under the TRUE DDL. A difference confirmed on it is a schema-valid counterexample → REFUTED.
- A2.2 REFUTED := replay CONFIRMED under the true DDL OR under the repaired instance. Widened stays a diagnostic only. The rule applies to
  every refuter and every population.
- A2.3 Reported separately: confirmed directly (true) vs only after repair, per tool.

## Amendment V1 — venue lock (2026-11-28, user decision "nhắm Q3 free"; earlier §7 text left unchanged)

- The Q4 option (Programming and Computer Software) is DROPPED. The target is a Scimago Q3 journal with no publication fee.
- LOCKED: e-Informatica Software Engineering Journal (Wrocław Univ. of Science and Technology), Software Q3 (SJR 0.405, investor_P10_venues_Q4.md V2),
  diamond OA ("CC-BY 4.0 without any fees", DOAJ has_apc False). Live author guide re-read 2026-11-28
  (https://www.e-informatyka.pl/einformatica/authors-guide/paper-requirements-and-recommendations/): the journal LaTeX template is mandatory;
  the structured abstract has the parts Context/Gap/Objective/Method/Contributions/Limitations/Implications; there is no length limit; keywords are required;
  a DOI is required for every reference that has one; affiliation e-mail and ORCID for all authors; CRediT (multi-author), competing interests and
  funding are obligatory; a GenAI declaration is obligatory if AI was used; data/code availability; single-blind review; the cover letter links the
  most relevant SOTA paper. Body ceiling = user rule of 5,000–7,000 words measured by Python (the venue has no cap).
- Fallback order: Journal of Universal Computer Science (Q3, diamond OA) → no-APC subscription routes at IJSEKE / Innovations in Systems and
  Software Engineering / Science of Computer Programming. Each no-fee route must be verified on the publisher page before switching.
- The investor final pass is scored against e-Informatica.
