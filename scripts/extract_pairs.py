# Extract E1 populations from SQL-RewriteBench execution reports (xlsx) into JSONL.
import openpyxl, glob, os, re, json, sys, collections, hashlib
SRC = sys.argv[1]; OUT = sys.argv[2]
LLM = {'direct_llm_deepseek','direct_llm_gpt55','direct_llm_kimi_k26','llm_r2_plan_gpt55','llm_r2_querycl_gpt55','official_rbot','quite'}
norm = lambda s: re.sub(r'\s+', ' ', (s or '')).strip().lower()
rc = {}; uns = {}; allrows = 0
for f in sorted(glob.glob(SRC + '/*.xlsx')):
    n = os.path.basename(f)
    m = n.replace('__execution_report.xlsx','').replace('_execution_report.xlsx','').replace('_benchmark','').replace('_plan_gpt55_plan','_plan_gpt55')
    if m not in LLM: continue
    rows = list(openpyxl.load_workbook(f, read_only=True)['Case Report'].iter_rows(values_only=True))
    h = rows[0]
    for r in rows[1:]:
        allrows += 1
        x = dict(zip(h, r)); x['method'] = m
        b = norm(x['benchmark_sql_sql']); w = norm(x['rewritten_sql_sql'])
        if not w or b == w: continue
        k = (b, w); t = str(x['cgoq_type'])
        if str(x['result_equal_exact']) == 'True': rc.setdefault(k, x)
        elif t == 'UNSAFE_REWRITE': uns.setdefault(k, x)
def rec(x, pop):
    pid = hashlib.sha1((norm(x['benchmark_sql_sql']) + '||' + norm(x['rewritten_sql_sql'])).encode()).hexdigest()[:12]
    return dict(pair_id=pid, population=pop, method=x['method'], case_name=x['case_name'], pool_type=x['pool_type'],
                sql_source=x['sql_source'], database=x['database'], cgoq_type=str(x['cgoq_type']),
                row_count=int(x['benchmark_sql_row_count'] or 0), result_equal_exact=str(x['result_equal_exact']),
                q1=x['benchmark_sql_sql'], q2=x['rewritten_sql_sql'])
rn = lambda d: int(d['benchmark_sql_row_count'] or 0)
H = [d for d in rc.values() if str(d['cgoq_type']) in ('PERFORMANCE_GAIN','SIMPLIFICATION_GAIN') and rn(d) >= 2]
RCALL = list(rc.values()); U = list(uns.values())
os.makedirs(OUT, exist_ok=True)
for name, D, pop in (('hstar_pairs.jsonl', H, 'Hstar'), ('rc_all_pairs.jsonl', RCALL, 'RC_all'), ('unsafe_neq_calib.jsonl', U, 'NEQ_calib_exec')):
    with open(os.path.join(OUT, name), 'w', encoding='utf-8', newline='\n') as fo:
        for d in D: fo.write(json.dumps(rec(d, pop), ensure_ascii=False) + '\n')
cl = lambda D: len({d['case_name'] for d in D})
print('report rows (LLM methods)', allrows)
print('H* pairs', len(H), 'clusters', cl(H), collections.Counter(str(d['sql_source']) for d in H))
print('RC_all pairs', len(RCALL), 'clusters', cl(RCALL), collections.Counter(str(d['sql_source']) for d in RCALL))
print('UNSAFE (exec-mismatch NEQ) pairs', len(U), 'clusters', cl(U), collections.Counter(str(d['sql_source']) for d in U))
print('H* by method', collections.Counter(d['method'] for d in H))
print('databases', collections.Counter(str(d['database']) for d in RCALL + U))
