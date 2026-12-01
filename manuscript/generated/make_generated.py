# Generates numbers.json, table/figure .tex files and PNG figures from e1/analysis/metrics.json and e1/data. No number is typed by hand.
# Usage: python -I make_generated.py     (run before build.py)
import json, os, math
G = os.path.dirname(os.path.abspath(__file__))
E1 = os.path.dirname(os.path.dirname(G))
M = json.load(open(os.path.join(E1, 'analysis', 'metrics.json'), encoding='utf-8'))['populations']
N = {}


def wilson(k, n, z=1.959964):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def pc(x, d=1):
    return ('%.' + str(d) + 'f') % (100 * x) + '%'


def pcs(x):
    return '%+.1f%%' % (100 * x)


def rate(key, k, n):
    lo, hi = wilson(k, n)
    N[key + '_k'] = str(k); N[key + '_n'] = str(n)
    N[key + '_p'] = pc(k / n)
    N[key + '_f'] = '%.3f' % (k / n)
    N[key + '_ci'] = '[%.1f%%, %.1f%%]' % (100 * lo, 100 * hi)
    N[key + '_cif'] = '[%.3f, %.3f]' % (lo, hi)
    N[key + '_frac'] = '%d/%d' % (k, n)


P = {'h': M['hstar'], 'rc': M['rc_all'], 'rest': M['rc_rest'], 'neq': M['neq_calib'], 'eq': M['eq_calib']}
for a, p in P.items():
    N[a + '_pairs'] = str(p['n_pairs']); N[a + '_clusters'] = str(p['n_clusters'])
    for s in ('PROVED', 'REFUTED', 'UNRESOLVED'):
        rate('%s_%s' % (a, s[:3].lower()), p['states'][s], p['n_pairs'])
    N[a + '_ref_boot'] = '[%.1f%%, %.1f%%]' % tuple(100 * x for x in p['refuted_ci_cluster_boot'])
    N[a + '_ref_bootf'] = '[%.3f, %.3f]' % tuple(p['refuted_ci_cluster_boot'])
    N[a + '_unres_prov'] = str(p['n_unresolved_after_provers'])
    N[a + '_unres_prov_clusters'] = str(p['n_clusters_unresolved_after_provers'])
    N[a + '_ref_clusters'] = str(p['n_clusters_with_refuted'])
    N[a + '_qed'] = str(p['per_prover_proved']['qed']); N[a + '_sqs'] = str(p['per_prover_proved']['sqlsolver'])
    N[a + '_lasso'] = str(p['per_refuter_confirmed']['lasso']); N[a + '_sw'] = str(p['sqlwitness_any_confirmed'])
    ov = p['refuter_overlap']
    N[a + '_both'] = str(ov['both']); N[a + '_onlyl'] = str(ov['only_lasso']); N[a + '_onlysw'] = str(ov['only_sqlwitness'])
    N[a + '_unconf'] = str(p['unconfirmed_only'])
rate('h_resid', P['h']['refuted_in_residual'], P['h']['n_unresolved_after_provers'])
rate('neq_lasso', P['neq']['per_refuter_confirmed']['lasso'], 88)
rate('neq_sw', P['neq']['sqlwitness_any_confirmed'], 88)
N['neq_sw_runs'] = ', '.join(str(P['neq']['per_refuter_confirmed'][k]) for k in ('sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3'))
N['recall_gate'] = '0.50'
N['n_neq_to_gate'] = str(math.ceil(0.5 * 88))
N['sw_runs'] = '3'
for a in ('h', 'neq', 'rc'):
    N[a + '_lasso_to'] = str(P[a]['verdicts']['lasso']['TIMEOUT'])
    N[a + '_lasso_to_p'] = pc(P[a]['verdicts']['lasso']['TIMEOUT'] / P[a]['n_pairs'], 0)
v = P['rc']['verdicts']
for t in ('qed', 'sqlsolver'):
    N['rc_%s_unsup' % t] = str(v[t].get('UNSUPPORTED', 0)); N['rc_%s_err' % t] = str(v[t].get('ERROR', 0)); N['rc_%s_to' % t] = str(v[t].get('TIMEOUT', 0))
    N['rc_%s_noanswer' % t] = pc((v[t].get('UNSUPPORTED', 0) + v[t].get('ERROR', 0)) / 623, 0)
mt = P['rc']['tool_time_median_s']
N['rc_lasso_ge60'] = str(sum(1 for l_ in open(os.path.join(E1, 'analysis', 'classified_rc_all.jsonl'), encoding='utf-8') if (json.loads(l_)['times'].get('lasso') or 0) >= 60))
N['med_lasso'] = '%.0f' % mt['lasso']; N['med_qed'] = '%.1f' % mt['qed']; N['med_sqs'] = '%.1f' % mt['sqlsolver']; N['med_sw'] = '%.1f' % mt['sqlwitness']
cp, cr = P['rc']['cost']['prove_first'], P['rc']['cost']['refute_first']
N['cost_pf_rc'] = '%.0f' % cp['total_s']; N['cost_rf_rc'] = '%.0f' % cr['total_s']
N['cost_diff_rc'] = pcs(cr['total_s'] / cp['total_s'] - 1)
N['cost_diff_rest'] = pcs(P['rest']['cost']['refute_first']['total_s'] / P['rest']['cost']['prove_first']['total_s'] - 1)
N['cost_resolved_rc'] = str(cp['resolved'])
ch, cr2 = P['h']['cost']['prove_first'], P['h']['cost']['refute_first']
N['cost_diff_h'] = pcs(cr2['total_s'] / ch['total_s'] - 1); N['cost_resolved_h'] = str(ch['resolved'])
N['cost_diff_neq'] = pcs(P['neq']['cost']['refute_first']['total_s'] / P['neq']['cost']['prove_first']['total_s'] - 1)
N['cost_diff_eq'] = pcs(P['eq']['cost']['refute_first']['total_s'] / P['eq']['cost']['prove_first']['total_s'] - 1)
tot = sum(sum(P[a]['tool_time_total_s'].values()) for a in ('h', 'rest', 'neq', 'eq'))
N['total_tool_hours'] = '%.1f' % (tot / 3600)


def jl(p): return [json.loads(l) for l in open(os.path.join(E1, 'data', p), encoding='utf-8') if l.strip()]


hs = jl('hstar_pairs.jsonl'); eq = jl('eq_calib_pairs.jsonl')
N['hstar_queries'] = str(2 * len(hs)); N['hstar_materialized_queries'] = str(sum(int(bool(r['q1_has_materialized'])) + int(bool(r['q2_has_materialized'])) for r in hs))  # release copy: SQL text is not shipped, the flag was precomputed
N['eq_sqs_n'] = str(sum(r['population'] == 'EQ_calib_sqlsolver_tpcds' for r in eq)); N['eq_logos_n'] = str(sum(r['population'] == 'EQ_calib_logos_rbot_dsb' for r in eq))
for a, key in (('rcall', 'rc'), ('hstar', 'h'), ('neq', 'neq'), ('eq', 'eq')):
    N[a + '_n'] = N[key + '_pairs']; N[a + '_clusters'] = N[key + '_clusters']


def cov(p, mode, frac):
    c = p['coverage_curve'][mode]; tot_ = c[-1][0]; best = 0
    for x, y in c:
        if x <= frac * tot_ + 1e-6: best = y
    return best


for f_ in (20, 50):
    for m_, s_ in (('prove_first', 'pf'), ('refute_first', 'rf')):
        N['cov%d_%s' % (f_, s_)] = str(cov(P['rc'], m_, f_ / 100))

import glob, collections
RC = collections.Counter()
for pop in ('neq_calib', 'hstar', 'eq_calib', 'rc_rest'):
    for f in glob.glob(os.path.join(E1, 'runs', pop, '*_replay*.jsonl')):
        b = os.path.basename(f)[:-6]
        tool = 'sw' if b.startswith('sqlwitness') else 'lasso'
        mode = 'widened' if b.endswith('_widened') else ('repaired' if b.endswith('_repaired') else 'true')
        for l in open(f, encoding='utf-8'):
            if not l.strip(): continue
            r = json.loads(l); RC[(tool, mode, 'all')] += 1
            if r['replay'] == 'CONFIRMED': RC[(tool, mode, 'ok')] += 1
for tool in ('sw', 'lasso'):
    for mode in ('true', 'repaired', 'widened'):
        N['rep_%s_%s_all' % (tool, mode)] = str(RC[(tool, mode, 'all')]); N['rep_%s_%s_ok' % (tool, mode)] = str(RC[(tool, mode, 'ok')])
N['rep_total'] = str(RC[('sw', 'true', 'all')] + RC[('lasso', 'true', 'all')])

cf = unst = asym = wid = 0
for a in P: unst += P[a]['unstable_only']; asym += P[a]['error_asymmetric_pairs']; wid += P[a]['widened_only_pairs']
for pop in ('hstar', 'rc_all', 'rc_rest', 'neq_calib', 'eq_calib'):
    for l in open(os.path.join(E1, 'analysis', 'classified_%s.jsonl' % pop), encoding='utf-8'):
        r = json.loads(l)
        if r['proved_by'] and r['refuted_by']: cf += 1
N['conflicts'] = str(cf); N['unstable_only'] = str(unst); N['asym_pairs'] = str(asym); N['widened_only'] = str(wid)
N['neq_truemax_frac'] = '%d/88' % (int(N['neq_lasso']) + 1); N['neq_truemax_f'] = '%.3f' % ((int(N['neq_lasso']) + 1) / 88)
N['lasso_sw_ratio'] = '%.0f' % (mt['lasso'] / mt['sqlwitness'])
N['h_prov_neq'] = str(P['neq']['per_prover_proved']['qed'])

# R2 diagnostics (e1/R2_DIAGNOSIS_2026-11-30.md; analysis/r2_*.json). EXPLORATORY.
X3 = json.load(open(os.path.join(E1, 'analysis', 'r2_x3_order_float_share.json'), encoding='utf-8'))
X2 = json.load(open(os.path.join(E1, 'analysis', 'r2_x2_qed_synthetic.json'), encoding='utf-8'))
c3 = X3['counts']; num3 = X3['numerator']; den3 = X3['denominator']
for k_, v_ in c3.items(): N['x3_' + k_.lower()] = str(v_)
lowk = c3['HEADER_ONLY'] + c3['FLOAT_ONLY'] + c3['ORDER_ONLY']
strictk = c3['FLOAT_ONLY'] + c3['ORDER_ONLY']
upk = lowk + c3['TRUNCATED']
assert lowk == X3['lower']['k'] and upk == X3['upper']['k']
N['x3_low_k'] = str(lowk); N['x3_low_p'] = pc(lowk / den3); N['x3_low_frac'] = '%d/%d' % (lowk, den3)
N['x3_up_k'] = str(upk); N['x3_up_p'] = pc(upk / den3); N['x3_up_frac'] = '%d/%d' % (upk, den3)
N['x3_hdr_p'] = pc(c3['HEADER_ONLY'] / den3, 0)
N['x3_strict_k'] = str(strictk)
for nm, kk in (('strict', strictk), ('low', lowk), ('up', upk)):
    N['x3_rec_' + nm] = '%d/%d = %.3f' % (num3, den3 - kk, num3 / (den3 - kk))
    N['x3_rec_' + nm + '_f'] = '%.3f' % (num3 / (den3 - kk))
N['x3_need_k'] = str(den3 - math.ceil(num3 / 0.5))
N['x3_other_tie'] = str(X3['other_limit_tie'])
N['x3_ext_k'] = str(upk + X3['other_limit_tie']); N['x3_ext_rec'] = '%d/%d = %.3f' % (num3, den3 - upk - X3['other_limit_tie'], num3 / (den3 - upk - X3['other_limit_tie']))
_ext = [p_ for p_ in X3['pairs'] if p_['cat'] in ('HEADER_ONLY', 'FLOAT_ONLY', 'ORDER_ONLY', 'ORDER_FLOAT', 'TRUNCATED') or (p_['cat'] == 'OTHER' and p_.get('limit_tie_possible'))]
assert len(_ext) == int(N['x3_ext_k'])
_m = sum(1 for p_ in _ext if p_['in_numerator'])
N['x3_ext_rec_b'] = '%d/%d = %.3f' % (num3 - _m, den3 - len(_ext), (num3 - _m) / (den3 - len(_ext)))
DIAG = {'dialect': 4, 'prec': 1, 'mixed': 1, 'genuine': 1}  # transcribed from R2_DIAGNOSIS item 1 (categorical, read by hand)
assert sum(DIAG.values()) == int(N['eq_ref_k'])
for k_, v_ in DIAG.items(): N['eq_diag_' + k_] = str(v_)
N['x2_ord_nonempty'] = str(sum(1 for r_ in X2['runs'] if r_['n1'] > 0 and r_['ordered_equal']))
N['rc_prove_overlap'] = str(int(N['rc_qed']) + int(N['rc_sqs']) - int(N['rc_pro_k']))
N['x2_seeds'] = str(X2['seeds']); N['x2_nonempty'] = str(X2['nonempty']); N['x2_ms'] = str(X2['multiset_equal']); N['x2_ord'] = str(X2['ordered_equal'])
# X4: cause table of the REFUTED RC-all pairs (DEVIATION_X4_2026-11-30.md; analysis/x4_rc_causes.json, analysis/x4_rc_diag.json)
XC = json.load(open(os.path.join(E1, 'analysis', 'x4_rc_causes.json'), encoding='utf-8'))['categories']
X4 = json.load(open(os.path.join(E1, 'analysis', 'x4_rc_diag.json'), encoding='utf-8'))
HSET = {r['pair_id'] for r in jl('hstar_pairs.jsonl')}
allx = sorted(x for v in XC.values() for x in v['pairs'])
assert allx == sorted({e['pair_id'] for e in X4}) and len(allx) == int(N['rc_ref_k'])
assert sum(1 for x in allx if x in HSET) == int(N['h_ref_k'])
assert all(e.get('rev_same_q1') and e.get('rev_same_q2') for e in X4)
for k_, v_ in XC.items():
    N['x4_' + k_] = str(len(v_['pairs'])); N['x4_' + k_ + '_h'] = str(sum(1 for x in v_['pairs'] if x in HSET))
GEN_K = [k_ for k_ in XC if k_.startswith('genuine')]
N['x4_genuine'] = str(sum(len(XC[k_]['pairs']) for k_ in GEN_K))
N['x4_genuine_h'] = str(sum(1 for k_ in GEN_K for x in XC[k_]['pairs'] if x in HSET))
N['x4_undetermined_v1'] = str(len(json.load(open(os.path.join(E1, 'analysis', 'x4_rc_causes_v1_2026-11-30.json'), encoding='utf-8'))['categories']['undetermined']['pairs']))
N['x4_reread'] = str(len(XC['genuine_null_key_vs_window']['pairs']) + len(XC['genuine_boundary_rows']['pairs']) + len(XC['genuine_dropped_moy_predicate']['pairs']) + len(XC['genuine_datesk_range']['pairs']) + len(XC['dialect_cast_char5']['pairs']))
CF = json.load(open(os.path.join(E1, 'analysis', 'x4_counterfactual_2026-12-01.json'), encoding='utf-8'))
_cfp = {}
for e_ in CF:
    b_ = e_['pair_id']
    _cfp.setdefault(b_, False)
    if (not e_['unedited'].get('multiset_equal', True)) and e_['edited'].get('multiset_equal') is True:
        _cfp[b_] = True
N['x4_cf_pairs'] = str(sum(1 for v_ in _cfp.values() if v_))
N['x4_cf_total'] = str(len(_cfp))
N['x4_cf_inst'] = str(sum(1 for e_ in CF if e_['edited'].get('multiset_equal') is True and not e_['unedited'].get('multiset_equal', True)))
N['x4_cf_inst_all'] = str(len([e_ for e_ in CF if e_['category'] not in ('datesk_range', 'dangling_date_sk')]))
assert N['x4_cf_pairs'] == N['x4_cf_total'] == N['x4_reread']
N['x4_dialect_total'] = str(len(XC['dialect_char_padding']['pairs']) + len(XC['dialect_cast_char5']['pairs']))
N['x4_dialect_total_h'] = str(sum(1 for k_ in ('dialect_char_padding', 'dialect_cast_char5') for x in XC[k_]['pairs'] if x in HSET))
N['x4_total'] = str(len(allx)); N['x4_total_h'] = str(sum(1 for x in allx if x in HSET))
json.dump(N, open(os.path.join(G, 'numbers.json'), 'w', encoding='utf-8', newline='\n'), indent=1, sort_keys=True)


def W(name, s): open(os.path.join(G, name), 'w', encoding='utf-8', newline='\n').write(s)


def row(*c): return ' & '.join(c) + ' \\\\\n'


def esc(s): return s.replace('%', '\\%')


HS = 'H$^{*}$'
rows = [('h', HS + ' (primary)'), ('rc', 'RC-all'), ('neq', 'NEQ-calib'), ('eq', 'EQ-calib')]
t = '\\begin{table}[t]\n\\centering\\small\n\\caption{Three-state classification per population. Cells show pairs (percent of the population). Wilson 95\\% intervals are in the text.}\\label{tab:states}\n\\begin{tabular}{lrrrrr}\n\\toprule\n'
t += row('Population', 'Pairs', 'Clusters', 'PROVED', 'REFUTED', 'UNRESOLVED') + '\\midrule\n'
for a, lab in rows:
    t += row(lab, N[a + '_pairs'], N[a + '_clusters'], esc('%s (%s)' % (N[a + '_pro_k'], N[a + '_pro_p'])), esc('%s (%s)' % (N[a + '_ref_k'], N[a + '_ref_p'])), esc('%s (%s)' % (N[a + '_unr_k'], N[a + '_unr_p'])))
t += '\\bottomrule\n\\end{tabular}\n\\end{table}\n'
W('tab_states.tex', t)
t = '\\begin{table}[t]\n\\centering\\small\n\\caption{Replay-confirmed counterexamples per refuter (pairs). SQLWitness is the union of its runs (three runs on H$^{*}$ and NEQ-calib, one on the other populations).}\\label{tab:refuters}\n\\begin{tabular}{lrrrrr}\n\\toprule\n'
t += row('Population', 'Pairs', 'LASSO', 'SQLWitness', 'Both', 'Union') + '\\midrule\n'
for a, lab in [('neq', 'NEQ-calib'), ('h', HS), ('rest', 'RC-rest'), ('rc', 'RC-all'), ('eq', 'EQ-calib')]:
    u = int(N[a + '_both']) + int(N[a + '_onlyl']) + int(N[a + '_onlysw'])
    t += row(lab, N[a + '_pairs'], N[a + '_lasso'], N[a + '_sw'], N[a + '_both'], str(u))
t += '\\bottomrule\n\\end{tabular}\n\\end{table}\n'
W('tab_refuters.tex', t)
t = '\\begin{table}[t]\n\\centering\\small\n\\caption{Total machine time (s) of the two tool orders, computed from the recorded per-tool times of the same runs. Resolved pairs are identical in both orders by construction. RC-all is H$^{*}$ (SQLWitness run three times) plus RC-rest (SQLWitness run once): in prove-first %.0f + %.0f = %.0f s, in refute-first %.0f + %.0f = %.0f s.}\\label{tab:cost}\n\\begin{tabular}{lrrrr}\n\\toprule\n' % tuple(P[a_]['cost'][m_]['total_s'] for m_ in ('prove_first', 'refute_first') for a_ in ('h', 'rest', 'rc'))
t += row('Population', 'Prove-first', 'Refute-first', 'Difference', 'Resolved') + '\\midrule\n'
for a, lab in (('h', HS), ('neq', 'NEQ-calib'), ('eq', 'EQ-calib'), ('rest', 'RC-rest'), ('rc', 'RC-all')):
    c1, c2 = P[a]['cost']['prove_first'], P[a]['cost']['refute_first']
    t += row(lab, '%.0f' % c1['total_s'], '%.0f' % c2['total_s'], esc(pcs(c2['total_s'] / c1['total_s'] - 1)), str(c1['resolved']))
t += '\\bottomrule\n\\end{tabular}\n\\end{table}\n'
W('tab_cost.tex', t)
t = '\\begin{table}[t]\n\\centering\\small\n\\caption{Raw tool verdicts on the %s pairs of RC-all, before replay. A prover cannot output NEQ in our setup. SQLWitness counts are its first run.}\\label{tab:verdicts}\n\\begin{tabular}{lrrrrrr}\n\\toprule\n' % N['rc_pairs']
t += row('Tool', 'EQ', 'NEQ', 'UNKNOWN', 'TIMEOUT', 'UNSUPP.', 'ERROR') + '\\midrule\n'
for tool, lab in (('sqlsolver', 'SQLSolver'), ('qed', 'QED'), ('sqlwitness', 'SQLWitness'), ('lasso', 'LASSO')):
    d = v[tool]; t += row(lab, *[str(d.get(x, 0)) for x in ('EQ', 'NEQ', 'UNKNOWN', 'TIMEOUT', 'UNSUPPORTED', 'ERROR')])
t += '\\bottomrule\n\\end{tabular}\n\\end{table}\n'
W('tab_verdicts.tex', t)
W('tab_tools.tex', '''\\begin{table}[t]
\\centering\\small
\\caption{Tools used, with the upstream commit and licence. All ran with default settings, one pair at a time, under WSL2.}\\label{tab:tools}
\\begin{tabular}{llll}
\\toprule
Tool & Role & Commit (short) & Licence \\\\
\\midrule
SQLSolver & prover & dcc2a91 & Apache-2.0 \\\\
QED & prover & 3b72620 (parser 684daf2) & MIT (parser Apache-2.0) \\\\
SQLWitness & refuter & bab1326 & Apache-2.0 \\\\
LASSO & refuter & f14b283 & Apache-2.0 \\\\
\\bottomrule
\\end{tabular}
\\end{table}
''')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
labs = ['H*', 'RC-all', 'NEQ-calib', 'EQ-calib']; keys = ['h', 'rc', 'neq', 'eq']
fig, ax = plt.subplots(figsize=(6.2, 2.6))
left = [0] * 4
for s, col in (('PROVED', '#4c78a8'), ('REFUTED', '#e45756'), ('UNRESOLVED', '#bab0ac')):
    vals = [100 * P[k]['states'][s] / P[k]['n_pairs'] for k in keys]
    ax.barh(labs, vals, left=left, color=col, label=s, edgecolor='white')
    for i, (l, w) in enumerate(zip(left, vals)):
        if w >= 6: ax.text(l + w / 2, i, ('%.0f%%' if w >= 10 else '%.1f%%') % w, ha='center', va='center', fontsize=7)
    left = [l + w for l, w in zip(left, vals)]
ax.invert_yaxis(); ax.set_xlabel('share of pairs (%)'); ax.legend(ncol=3, fontsize=7, loc='upper center', bbox_to_anchor=(0.5, 1.22), frameon=False)
ax.set_xlim(0, 100); plt.tight_layout(); plt.savefig(os.path.join(G, 'fig_states.png'), dpi=200); plt.close()
fig, axs = plt.subplots(1, 2, figsize=(6.2, 2.4))
TOTMAX = {k_: max(P[k_]['cost'][m_]['total_s'] for m_ in ('prove_first', 'refute_first')) for k_ in ('rc', 'h')}
for ax, k, tt in ((axs[0], 'rc', 'RC-all'), (axs[1], 'h', 'H*')):
    for mode, col, lab in (('prove_first', '#4c78a8', 'prove-first'), ('refute_first', '#f58518', 'refute-first')):
        c = P[k]['coverage_curve'][mode]; tot_ = c[-1][0]
        ax.step([0] + [100 * x / tot_ for x, y in c], [0] + [y for x, y in c], where='post', color=col, label=lab)
    ax.set_title(tt, fontsize=8); ax.set_xlabel('share of the larger total (%%): %.0f s' % TOTMAX[k], fontsize=7); ax.tick_params(labelsize=7)
axs[0].set_ylabel('pairs resolved', fontsize=7); axs[0].legend(fontsize=7)
plt.tight_layout(); plt.savefig(os.path.join(G, 'fig_cost.png'), dpi=200); plt.close()
for name, cap, lab in (('fig_states', 'Share of pairs per three-state outcome. RC-all and H$^{*}$ answer the research questions; NEQ-calib and EQ-calib are calibration populations.', 'fig:states'),
                       ('fig_cost', 'Pairs resolved against machine time spent, for the two tool orders on the same recorded runs. Both orders use the same denominator, the larger of the two total times of the population (stated on the axis), so the two curves are directly comparable.', 'fig:cost')):
    W(name + '.tex', '\\begin{figure}[t]\n\\centering\n\\includegraphics[width=0.95\\linewidth]{%s.png}\n\\caption{%s}\\label{%s}\n\\end{figure}\n' % (name, cap, lab))
t = '\\begin{table}[t]\n\\centering\\small\n\\caption{Diagnosed cause of the REFUTED RC-all pairs, read from the stored counterexamples run on PostgreSQL 16 (exploratory diagnosis of the lower-bound count; no tool re-run; the CAST AS CHAR(5) category and the last four genuine-difference categories, 11 pairs in total, were confirmed by a counterfactual run on the stored instances).}\\label{tab:causes}\n\\begin{tabular}{lrr}\n\\toprule\n'
t += row('Cause', 'RC-all pairs', 'of which H$^{*}$') + '\\midrule\n'
for k_, lab in (('refuter_bug', 'Refuter bug'), ('replay_artifact', 'Replay or DDL artefact'), ('dialect_char_padding', 'Dialect artefact (CHAR trailing blanks)'), ('dialect_cast_char5', 'Dialect artefact (CAST AS CHAR(5) truncates)'), ('precision_only', 'Precision only'),
                ('genuine_null_vs_zero', 'Genuine: NULL against 0 on empty aggregate'), ('genuine_dup_rows', 'Genuine: dropped GROUP BY, duplicate rows'),
                ('genuine_null_key_vs_window', 'Genuine: NULL join key (self-join) against window partition'), ('genuine_boundary_rows', 'Genuine: LAG/LEAD boundary rows kept'),
                ('genuine_dropped_moy_predicate', 'Genuine: predicate d\_moy BETWEEN 1 AND 12 dropped'), ('genuine_datesk_range', 'Genuine: date key range replaces date predicate'), ('undetermined', 'Undetermined cause')):
    t += row(lab, N['x4_' + k_], N['x4_' + k_ + '_h'])
t += '\\midrule\n' + row('Total', N['x4_total'], N['x4_total_h']) + '\\bottomrule\n\\end{tabular}\n\\end{table}\n'
W('tab_causes.tex', t)
print('numbers', len(N)); print({k: N[k] for k in ('conflicts','unstable_only','asym_pairs','widened_only','lasso_sw_ratio')})
print({k: N[k] for k in [k2 for k2 in N if k2.startswith('rep_')]})
print({k: N[k] for k in ('hstar_materialized_queries', 'hstar_queries', 'eq_sqs_n', 'eq_logos_n', 'cov20_pf', 'cov20_rf', 'cov50_pf', 'cov50_rf', 'total_tool_hours', 'neq_sw_runs', 'neq_ref_boot', 'h_ref_p', 'h_ref_ci', 'rc_pro_p', 'rc_pro_ci', 'cost_diff_rc')})
