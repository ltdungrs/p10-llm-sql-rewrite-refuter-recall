# R2 X3 (EXPLORATORY, see DEVIATION_R2_2026-11-30.md): share of NEQ-calib pairs whose SF10 difference is only ordering/float/header.
# Usage: python -I r2_x3_order_float_share.py <dir with the 8 execution-report xlsx> <e1 dir> <out json>
import openpyxl, glob, os, re, json, sys, csv, io, hashlib, collections
from decimal import Decimal

SRC, E1, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
LLM = {'direct_llm_deepseek', 'direct_llm_gpt55', 'direct_llm_kimi_k26', 'llm_r2_plan_gpt55', 'llm_r2_querycl_gpt55', 'official_rbot', 'quite'}
norm = lambda s: re.sub(r'\s+', ' ', (s or '')).strip().lower()
CAP = 32767

uns = {}
sha = {}
for f in sorted(glob.glob(SRC + '/*.xlsx')):
    n = os.path.basename(f)
    m = n.replace('__execution_report.xlsx', '').replace('_execution_report.xlsx', '').replace('_benchmark', '').replace('_plan_gpt55_plan', '_plan_gpt55')
    sha[n] = hashlib.sha256(open(f, 'rb').read()).hexdigest()
    if m not in LLM:
        continue
    rows = list(openpyxl.load_workbook(f, read_only=True)['Case Report'].iter_rows(values_only=True))
    h = rows[0]
    for r in rows[1:]:
        x = dict(zip(h, r)); x['method'] = m
        b = norm(x['benchmark_sql_sql']); w = norm(x['rewritten_sql_sql'])
        if not w or b == w:
            continue
        k = (b, w)
        if str(x['result_equal_exact']) != 'True' and str(x['cgoq_type']) == 'UNSAFE_REWRITE':
            uns.setdefault(k, x)
byid = {hashlib.sha1((k[0] + '||' + k[1]).encode()).hexdigest()[:12]: x for k, x in uns.items()}
want = [json.loads(l) for l in open(os.path.join(E1, 'data/unsafe_neq_calib.jsonl'), encoding='utf-8')]
assert set(byid) == {d['pair_id'] for d in want} and len(want) == 88, 'pair id mismatch'


def top_level(sql):
    s = re.sub(r"'(?:[^']|'')*'", "''", sql)
    s = re.sub(r"--[^\n]*", " ", s); s = re.sub(r"/\*.*?\*/", " ", s, flags=re.S)
    p = None
    while p != s:
        p = s; s = re.sub(r"\([^()]*\)", " ", s)
    return s.lower()


def strip_top_order(sql):
    s = re.sub(r"--[^\n]*", " ", sql)
    s = re.sub(r"\border\s+by\b[^)]*$", " ", s.rstrip().rstrip(';'), flags=re.I | re.S)
    return norm(s.rstrip().rstrip(';'))


def cell(v):
    v = v.strip()
    try:
        d = Decimal(v)
        if d == 0:
            return 'N:0'
        e = d.adjusted()
        return 'N:' + str(d.quantize(Decimal(1).scaleb(e - 5)).normalize())
    except Exception:
        return 'S:' + v


def parse(t):
    rd = list(csv.reader(io.StringIO(t)))
    return rd[0], rd[1:]


res = []
for d in want:
    x = byid[d['pair_id']]
    t1, t2 = str(x['benchmark_sql_result'] or ''), str(x['rewritten_sql_result'] or '')
    n1, n2 = int(x['benchmark_sql_row_count'] or 0), int(x['rewritten_sql_row_count'] or 0)
    q1, q2 = d['q1'], d['q2']
    tl1, tl2 = top_level(q1), top_level(q2)
    tie = bool(re.search(r'\blimit\s+\d+', tl1)) and bool(re.search(r'\blimit\s+\d+', tl2))
    rec = dict(pair_id=d['pair_id'], case=d['case_name'], method=d['method'], db=d['database'], rows1=n1, rows2=n2,
               len1=len(t1), len2=len(t2), struct_order_only=(strip_top_order(q1) == strip_top_order(q2)))
    if n1 != n2:
        rec['cat'] = 'CARDINALITY'
    elif len(t1) >= CAP or len(t2) >= CAP:
        rec['cat'] = 'TRUNCATED'
    else:
        h1, r1 = parse(t1); h2, r2 = parse(t2)
        e1 = [tuple(c.strip() for c in r) for r in r1]; e2 = [tuple(c.strip() for c in r) for r in r2]
        f1 = [tuple(cell(c) for c in r) for r in r1]; f2 = [tuple(cell(c) for c in r) for r in r2]
        raw1 = [tuple(r) for r in r1]; raw2 = [tuple(r) for r in r2]
        rec['basis'] = 'raw' if raw1 == raw2 else ('strip' if e1 == e2 else ('float' if f1 == f2 else 'multiset'))
        if e1 == e2 and h1 != h2:
            rec['cat'] = 'HEADER_ONLY'
        elif e1 == e2:
            rec['cat'] = 'FLOAT_ONLY'
        elif f1 == f2:
            rec['cat'] = 'FLOAT_ONLY'
        elif collections.Counter(e1) == collections.Counter(e2):
            rec['cat'] = 'ORDER_ONLY'
        elif collections.Counter(f1) == collections.Counter(f2):
            rec['cat'] = 'ORDER_FLOAT'
        else:
            rec['cat'] = 'OTHER'
            rec['limit_tie_possible'] = tie
            rec['diff_rows'] = sum(((collections.Counter(f1) - collections.Counter(f2)) + (collections.Counter(f2) - collections.Counter(f1))).values())
    res.append(rec)

cls = {json.loads(l)['pair_id']: json.loads(l) for l in open(os.path.join(E1, 'analysis/classified_neq_calib.jsonl'), encoding='utf-8')}
for r in res:
    r['in_numerator'] = cls[r['pair_id']]['state'] == 'REFUTED'
cnt = collections.Counter(r['cat'] for r in res)
SAFE = {'HEADER_ONLY', 'FLOAT_ONLY', 'ORDER_ONLY', 'ORDER_FLOAT'}
low = [r for r in res if r['cat'] in SAFE]
trunc = [r for r in res if r['cat'] == 'TRUNCATED']
trunc_s = [r for r in trunc if r['struct_order_only']]
num = sum(r['in_numerator'] for r in res)


def rec_variants(S):
    k = len(S); m = sum(r['in_numerator'] for r in S)
    return dict(k=k, m_in_numerator=m, A=[num, 88 - k, num / (88 - k)], B=[num - m, 88 - k, (num - m) / (88 - k)])


out = dict(counts=dict(cnt), numerator=num, denominator=88, gate_recall=num / 88,
           lower=rec_variants(low), lower_plus_struct_trunc=rec_variants(low + trunc_s), upper=rec_variants(low + trunc),
           other_limit_tie=sum(1 for r in res if r.get('limit_tie_possible')), trunc_struct=len(trunc_s),
           input_sha256=sha, pairs=res)
json.dump(out, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(json.dumps({k: v for k, v in out.items() if k not in ('pairs', 'input_sha256')}, indent=1))
