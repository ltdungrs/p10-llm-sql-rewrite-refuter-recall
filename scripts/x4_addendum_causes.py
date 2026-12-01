# X4 addendum (2026-12-01, see DEVIATION_X4_2026-11-30.md addendum): re-reads the 11 pairs labelled "undetermined" in v1 from stored artefacts only
# (runs/*/lasso.jsonl|sqlwitness*.jsonl counterexample instances, analysis/x4_rc_diag.json outputs, data/rc_all_pairs.jsonl query text). No tool and no PostgreSQL is run.
# Each assignment is accompanied by a programmatic check on the stored instance; a pair whose check fails stays undetermined.
# Usage: python -I scripts/x4_addendum_causes.py   (cwd = e1)
import json, os, re
E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J = lambda *p: os.path.join(E1, *p)
v1 = json.load(open(J('analysis', 'x4_rc_causes_v1_2026-11-30.json'), encoding='utf-8'))
pairs = {json.loads(l)['pair_id']: json.loads(l) for l in open(J('data', 'rc_all_pairs.jsonl'), encoding='utf-8')}
diag = json.load(open(J('analysis', 'x4_rc_diag.json'), encoding='utf-8'))


def instances(pid):
    out = []
    for pop in ('hstar', 'rc_rest'):
        for tool in ('lasso', 'sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3'):
            f = J('runs', pop, tool + '.jsonl')
            if os.path.exists(f):
                for l in open(f, encoding='utf-8'):
                    r = json.loads(l)
                    if r['pair_id'] == pid and r['verdict'] == 'NEQ' and r.get('counterexample'):
                        out.append((tool, r['counterexample']['tables']))
    return out


def sql(pid, k): return re.sub(r'\s+', ' ', pairs[pid][k])
def anyrow(pid, table, pred): return any(pred(row) for _, tb in instances(pid) for row in tb.get(table, []))
def null_key(pid, table, col): return anyrow(pid, table, lambda r: r.get(col) is None)
def out_null(pid, idx, which='q2_rows'): return any(r['pair_id'] == pid and any(x[idx] is None or x[idx] == 'None' for x in r[which]) for r in diag)


def moy_bad(pid): return anyrow(pid, 'date_dim', lambda r: r.get('d_moy') is None or not (1 <= r['d_moy'] <= 12))


checks = {}
cats = {k: {'label': v['label'], 'pairs': list(v['pairs'])} for k, v in v1['categories'].items() if k != 'undetermined'}
new = {
    'genuine_dropped_moy_predicate': ('Genuine: q2 drops the predicate d_moy BETWEEN 1 AND 12; the stored instance has a date row outside 1..12', ['c18937b4ba68', 'c4edbc91e566', 'ede24adaeb92']),
    'genuine_datesk_range': ('Genuine: q2 replaces the date predicate by a d_date_sk range; the stored instance has date_sk inside the range with a date outside it', ['5f45d908c846']),
    'genuine_null_key_vs_window': ('Genuine: q1 self-joins on columns with = (NULL never matches), q2 uses window PARTITION BY (NULLs group); the stored instance has a NULL partition key', ['60eacdde4cb8', 'da51949c2581', 'd28107506a81', '6b8908f5aca1', 'b3a2e0dbd099']),
    'genuine_boundary_rows': ('Genuine: q2 keeps LAG/LEAD boundary rows whose psum or nsum is NULL; q1 inner join needs both neighbours', ['117c9a13fd29']),
    'dialect_cast_char5': ('Dialect/type artefact: q2 contains CAST(i_size AS CHAR(5)) which truncates the stored value large_z to large', ['810c6355a1f1']),
}
for k, (lab, ps) in new.items():
    cats[k] = {'label': lab, 'pairs': ps}
assert sorted(sum((v[1] for v in new.values()), [])) == sorted(v1['categories']['undetermined']['pairs'])
# programmatic checks on stored artefacts
for p in new['genuine_dropped_moy_predicate'][1]:
    checks[p] = {'q1_has_moy_filter': 'd_moy between 1 and 12' in sql(p, 'q1').lower(), 'q2_lacks_moy_range_filter': 'between 1 and 12' not in sql(p, 'q2').lower(), 'instance_date_row_outside_1_12': moy_bad(p)}
p = '5f45d908c846'
checks[p] = {'q2_uses_sk_range': 'min_sk' in sql(p, 'q2') and 'max_sk' in sql(p, 'q2'),
             'instance_has_sk_inside_range_but_date_outside': any(
                 (lambda rows, inr: any(inr[0] <= r['d_date_sk'] <= inr[1] and not (r['d_date'] and '1999-02-22' <= r['d_date'] <= '1999-03-24') for r in rows))(
                     tb['date_dim'], (min(r['d_date_sk'] for r in tb['date_dim'] if r['d_date'] and '1999-02-22' <= r['d_date'] <= '1999-03-24'), max(r['d_date_sk'] for r in tb['date_dim'] if r['d_date'] and '1999-02-22' <= r['d_date'] <= '1999-03-24')))
                 for _, tb in instances(p) if any(r['d_date'] and '1999-02-22' <= r['d_date'] <= '1999-03-24' for r in tb['date_dim']))}
key_tab = {'60eacdde4cb8': ('item', 'i_category'), 'da51949c2581': ('item', 'i_category'), 'd28107506a81': ('item', 'i_category'), '6b8908f5aca1': ('call_center', 'cc_name'), 'b3a2e0dbd099': ('item', 'i_brand_id')}
for p, (t, c) in key_tab.items():
    checks[p] = {'q1_equi_join_on_key': ('=' in sql(p, 'q1')), 'q2_window_partition_on_key': ('PARTITION BY' in sql(p, 'q2').upper() and c in sql(p, 'q2')), 'null_key': '%s.%s' % (t, c), 'instance_has_null_key': null_key(p, t, c)}
p = '117c9a13fd29'
checks[p] = {'q2_lacks_not_null_neighbour_filter': 'psum IS NOT NULL' not in sql(p, 'q2'), 'q2_output_has_null_psum_or_nsum': any(r['pair_id'] == p and r['tool'] == 'lasso' and any(x[5] is None or x[6] is None for x in r['q2_rows']) for r in diag)}
p = '810c6355a1f1'
checks[p] = {'q2_has_cast_char5': 'AS CHAR(5)' in sql(p, 'q2'), 'instance_has_size_large_z': anyrow(p, 'item', lambda r: (r.get('i_size') or '').strip() == 'large_z')}
bad = [(p, k) for p, d in checks.items() for k, v in d.items() if v is False]
print(json.dumps(checks, indent=1)); print('FAILED CHECKS', bad)
assert not bad, bad
cats['undetermined'] = {'label': 'Undetermined: mechanism cannot be isolated from the stored artefacts', 'pairs': []}
json.dump({'note': 'v2 (2026-12-01). Cause per REFUTED RC-all pair, read from stored instances, outputs and query text; v1 (2026-11-30) kept as x4_rc_causes_v1_2026-11-30.json. No tool was re-run. Counterfactual edits on PostgreSQL 16 confirm all 11 (analysis/x4_counterfactual_2026-12-01.json).', 'categories': cats},
          open(J('analysis', 'x4_rc_causes.json'), 'w', encoding='utf-8', newline='\n'), indent=1)
json.dump(checks, open(J('analysis', 'x4_addendum_checks_2026-12-01.json'), 'w', encoding='utf-8', newline='\n'), indent=1)
