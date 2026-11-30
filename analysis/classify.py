# E1 analysis: three-state classification, calibration, refute-first vs prove-first cost, LASSO vs SQLWitness.
# Usage: python -I classify.py <e1_root>   -> writes analysis/metrics.json and prints a summary.
import json, os, sys, glob, math, random, collections

E1 = os.path.abspath(sys.argv[1])
PROVERS = ['sqlsolver', 'qed']
REFUTERS = ['sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3', 'lasso']
SW = ['sqlwitness', 'sqlwitness_r2', 'sqlwitness_r3']
POPS = {'hstar': 'data/hstar_pairs.jsonl', 'rc_all': 'data/rc_all_pairs.jsonl', 'rc_rest': 'data/rc_rest_pairs.jsonl',
        'neq_calib': 'data/unsafe_neq_calib.jsonl', 'eq_calib': 'data/eq_calib_pairs.jsonl'}


def jl(p):
    if not os.path.exists(p):
        return []
    return [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]


def wilson(k, n, z=1.959964):
    if n == 0:
        return [None, None]
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def cluster_boot(rows, key, flag, B=2000, seed=20261128):
    cl = collections.defaultdict(list)
    for r in rows:
        cl[r[key]].append(1 if flag(r) else 0)
    ids = list(cl); rnd = random.Random(seed); est = []
    if not ids:
        return [None, None]
    for _ in range(B):
        s = [rnd.choice(ids) for _ in ids]
        n = sum(len(cl[i]) for i in s); k = sum(sum(cl[i]) for i in s)
        est.append(k / n if n else 0)
    est.sort()
    return [round(est[int(0.025 * B)], 4), round(est[int(0.975 * B) - 1], 4)]


def load_results(pop):
    res = {}; rep = {}; DIAG.clear(); WID.clear(); REPAIRED.clear()
    for d in (['hstar', 'rc_rest'] if pop == 'rc_all' else [pop]):
        for t in PROVERS + REFUTERS:
            for r in jl(os.path.join(E1, 'runs', d, t + '.jsonl')):
                res.setdefault(r['pair_id'], {})[t] = r
        for t in REFUTERS:
            for r in jl(os.path.join(E1, 'runs', d, t + '_replay.jsonl')):
                rep[(r['pair_id'], t)] = r['replay']
                DIAG[(r['pair_id'], t)] = str(r.get('detail', ''))
            for r in jl(os.path.join(E1, 'runs', d, t + '_replay_widened.jsonl')):
                WID[(r['pair_id'], t)] = r['replay']
            for r in jl(os.path.join(E1, 'runs', d, t + '_replay_repaired.jsonl')):
                if r['replay'] == 'CONFIRMED' and rep.get((r['pair_id'], t)) != 'CONFIRMED':
                    rep[(r['pair_id'], t)] = 'CONFIRMED'; REPAIRED.add((r['pair_id'], t))
    return res, rep


DIAG = {}; WID = {}; REPAIRED = set()


def decisive(pid, t, res, rep):
    r = res.get(pid, {}).get(t)
    if r is None:
        return None
    if t in PROVERS:
        return 'EQ' if r['verdict'] == 'EQ' else None
    if r['verdict'] == 'NEQ':
        return 'NEQ' if rep.get((pid, t)) == 'CONFIRMED' else None
    return None


def classify(pairs, res, rep):
    out = []
    for p in pairs:
        pid = p['pair_id']
        proved = [t for t in PROVERS if decisive(pid, t, res, rep) == 'EQ']
        refuted = [t for t in REFUTERS if decisive(pid, t, res, rep) == 'NEQ']
        unstable = [t for t in REFUTERS if res.get(pid, {}).get(t, {}).get('verdict') == 'NEQ' and rep.get((pid, t)) == 'UNSTABLE']
        unconf = [t for t in REFUTERS if res.get(pid, {}).get(t, {}).get('verdict') == 'NEQ' and rep.get((pid, t)) not in ('CONFIRMED', 'UNSTABLE')]
        state = 'SOUNDNESS-CONFLICT' if proved and refuted else 'PROVED' if proved else 'REFUTED' if refuted else 'UNRESOLVED'
        ran = {t: res.get(pid, {}).get(t, {}).get('verdict', 'NOT_RUN') for t in PROVERS + REFUTERS}
        out.append(dict(pair_id=pid, cluster=p.get('case_name', pid), state=state, proved_by=proved, refuted_by=refuted,
                        refuted_unstable=unstable, refuted_unconfirmed=unconf, verdicts=ran,
                        times={t: res.get(pid, {}).get(t, {}).get('time_s') for t in PROVERS + REFUTERS}))
    return out


def order_cost(rows, order, budget=None):
    tot = 0.0; resolved = 0; missing = 0
    for r in rows:
        for t in order:
            ts = r['times'].get(t)
            if ts is None:
                missing += 1; continue
            tot += ts
            if (t in PROVERS and t in r['proved_by']) or (t in REFUTERS and t in r['refuted_by']):
                resolved += 1; break
    return dict(order=order, total_s=round(tot, 2), resolved=resolved, missing_runs=missing)


def coverage_curve(rows, order, budgets):
    curve = []
    for B in budgets:
        spent = 0.0; res = 0
        for r in rows:
            for t in order:
                ts = r['times'].get(t) or 0.0
                if spent + ts > B:
                    break
                spent += ts
                if (t in PROVERS and t in r['proved_by']) or (t in REFUTERS and t in r['refuted_by']):
                    res += 1; break
        curve.append([B, res])
    return curve


M = {'populations': {}}
for pop, f in POPS.items():
    pairs = jl(os.path.join(E1, f))
    res, rep = load_results(pop)
    if not res:
        continue
    rows = classify(pairs, res, rep)
    n = len(rows); st = collections.Counter(r['state'] for r in rows)
    vc = {t: dict(collections.Counter(r['verdicts'][t] for r in rows)) for t in PROVERS + REFUTERS}
    unres_after_prover = [r for r in rows if not r['proved_by']]
    ref_in_resid = sum(1 for r in unres_after_prover if r['refuted_by'])
    clusters = {r['cluster'] for r in rows}
    cl_unres = {r['cluster'] for r in unres_after_prover}
    cl_ref = {r['cluster'] for r in rows if r['refuted_by']}
    P = dict(n_pairs=n, n_clusters=len(clusters), states=dict(st), verdicts=vc,
             proved_rate=round(st['PROVED'] / n, 4) if n else None, proved_ci=wilson(st['PROVED'], n),
             refuted_rate=round((st['REFUTED'] + st['SOUNDNESS-CONFLICT']) / n, 4) if n else None,
             refuted_ci_wilson=wilson(st['REFUTED'] + st['SOUNDNESS-CONFLICT'], n),
             refuted_ci_cluster_boot=cluster_boot(rows, 'cluster', lambda r: bool(r['refuted_by'])),
             n_unresolved_after_provers=len(unres_after_prover), n_clusters_unresolved_after_provers=len(cl_unres),
             refuted_in_residual=ref_in_resid,
             refuted_in_residual_rate=round(ref_in_resid / len(unres_after_prover), 4) if unres_after_prover else None,
             refuted_in_residual_ci=wilson(ref_in_resid, len(unres_after_prover)),
             n_clusters_with_refuted=len(cl_ref),
             unstable_only=sum(1 for r in rows if r['refuted_unstable'] and not r['refuted_by']),
             unconfirmed_only=sum(1 for r in rows if r['refuted_unconfirmed'] and not r['refuted_by']),
             per_refuter_confirmed={t: sum(1 for r in rows if t in r['refuted_by']) for t in REFUTERS},
             confirmed_via_repair_only={t: sum(1 for r in rows if t in r['refuted_by'] and (r['pair_id'], t) in REPAIRED) for t in REFUTERS},
             sqlwitness_any_confirmed=sum(1 for r in rows if set(SW) & set(r['refuted_by'])),
             widened_only_pairs=sum(1 for r in rows if not r['refuted_by'] and any(WID.get((r['pair_id'], t)) == 'CONFIRMED' for t in REFUTERS)),
             error_asymmetric_pairs=sum(1 for r in rows if not r['refuted_by'] and any('ERROR_ASYMMETRIC' in DIAG.get((r['pair_id'], t), '') for t in REFUTERS)),
             per_prover_proved={t: sum(1 for r in rows if t in r['proved_by']) for t in PROVERS},
             refuter_overlap=dict(both=sum(1 for r in rows if 'lasso' in r['refuted_by'] and set(SW) & set(r['refuted_by'])),
                                  only_sqlwitness=sum(1 for r in rows if 'lasso' not in r['refuted_by'] and set(SW) & set(r['refuted_by'])),
                                  only_lasso=sum(1 for r in rows if r['refuted_by'] == ['lasso'])),
             tool_time_median_s={t: (sorted(x for x in (r['times'][t] for r in rows) if x is not None) or [None])[
                 len([x for x in (r['times'][t] for r in rows) if x is not None]) // 2] for t in PROVERS + REFUTERS},
             tool_time_total_s={t: round(sum(r['times'][t] or 0 for r in rows), 2) for t in PROVERS + REFUTERS})
    orders = {'prove_first': PROVERS + REFUTERS, 'refute_first': REFUTERS + PROVERS}
    P['cost'] = {k: order_cost(rows, o) for k, o in orders.items()}
    tot_max = max(v['total_s'] for v in P['cost'].values()) or 1
    budgets = [round(tot_max * f, 1) for f in (0.05, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0)]
    P['coverage_curve'] = {k: coverage_curve(rows, o, budgets) for k, o in orders.items()}
    M['populations'][pop] = P
    with open(os.path.join(E1, 'analysis', 'classified_%s.jsonl' % pop), 'w', encoding='utf-8', newline='\n') as fo:
        for r in rows:
            fo.write(json.dumps(r) + '\n')
with open(os.path.join(E1, 'analysis', 'metrics.json'), 'w', encoding='utf-8', newline='\n') as fo:
    json.dump(M, fo, indent=1, sort_keys=True)
for pop, P in M['populations'].items():
    print(pop, 'n', P['n_pairs'], 'clusters', P['n_clusters'], 'states', P['states'], 'resid', P['n_unresolved_after_provers'],
          'resid_clusters', P['n_clusters_unresolved_after_provers'], 'refuted_in_resid', P['refuted_in_residual'],
          'per_refuter', P['per_refuter_confirmed'], 'per_prover', P['per_prover_proved'])
    print('   cost', P['cost'])
