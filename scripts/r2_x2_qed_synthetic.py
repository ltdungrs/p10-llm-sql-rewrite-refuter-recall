# R2 X2 (DIAGNOSTIC, see DEVIATION_R2_2026-11-30.md): bag comparison of the two EQUIV-037 queries on small synthetic PG16 instances.
# Run in WSL: nice -n 19 python3 scripts/r2_x2_qed_synthetic.py <out json>   (cwd = e1)
import json, os, sys, random, collections
E1 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(E1, 'tools', 'replay')); sys.path.insert(0, os.path.join(E1, 'tools', 'common'))
import replay_pg as R
import e1common as C

pair = [p for p in C.load_pairs(os.path.join(E1, 'data/unsafe_neq_calib.jsonl')) if p['pair_id'] == '7ba57dace24d'][0]
ddl_text = C.read_ddl(); ddl_tables = C.parse_ddl(ddl_text)
conn = C.pg_connect()
names = ['Abbott', 'Adams', 'Adler', 'Clark', 'Clark', 'Dudley']
firsts = ['Lori', 'Linda', 'Chris', 'Chris', 'Eric']
sal = ['Ms.', 'Mr.', 'Dr.', 'Sir']


def gen(seed):
    r = random.Random(seed)
    d = [dict(d_date_sk=i, d_dom=r.choice([1, 2, 3, 25, 26, 27, 28, 10, 15]), d_year=r.choice([1999, 2000, 2001, 2002])) for i in range(1, 13)]
    s = [dict(s_store_sk=i, s_county=r.choice(['Williamson County', 'Williamson County', 'Other County'])) for i in range(1, 5)]
    h = [dict(hd_demo_sk=i, hd_buy_potential=r.choice(['501-1000', 'Unknown', '>10000']), hd_vehicle_count=r.randint(0, 3), hd_dep_count=r.randint(0, 6)) for i in range(1, 9)]
    c = [dict(c_customer_sk=i, c_last_name=r.choice(names), c_first_name=r.choice(firsts), c_salutation=r.choice(sal), c_preferred_cust_flag=r.choice(['Y', 'N'])) for i in range(1, 13)]
    okd = [x['d_date_sk'] for x in d if x['d_dom'] in (1, 2, 3, 25, 26, 27, 28) and x['d_year'] in (2000, 2001, 2002)] or [1]
    oks = [x['s_store_sk'] for x in s if x['s_county'] == 'Williamson County'] or [1]
    okh = [x['hd_demo_sk'] for x in h if x['hd_buy_potential'] in ('501-1000', 'Unknown') and x['hd_vehicle_count'] > 0 and x['hd_dep_count'] / x['hd_vehicle_count'] > 1.2] or [1]
    ss = []
    for t in range(1, 31):
        cust = r.randint(1, 12)
        for item in range(1, r.randint(13, 22) + 1):
            good = r.random() < 0.9
            ss.append(dict(ss_ticket_number=t, ss_customer_sk=cust, ss_sold_date_sk=r.choice(okd) if good else r.randint(1, 12),
                           ss_store_sk=r.choice(oks) if good else r.randint(1, 4), ss_hdemo_sk=r.choice(okh) if good else r.randint(1, 8),
                           ss_item_sk=item))
    return R.repair_tables({'date_dim': d, 'store': s, 'household_demographics': h, 'customer': c, 'store_sales': ss}, ddl_tables)


def run(cex, q):
    schema = 'r2x2_%d' % os.getpid()
    C.fresh_schema(conn, schema, ddl_text)
    cur = conn.cursor(); cur.execute('SET search_path TO "%s"' % schema)
    R.insert_rows(cur, cex, ddl_tables); conn.commit()
    cur.execute('SET statement_timeout = 30000'); cur.execute(q.strip().rstrip(';')); rows = cur.fetchall(); conn.commit()
    cur.close(); C.drop_schema(conn, schema)
    return [tuple(x.strip() if isinstance(x, str) else x for x in r) for r in rows]


out = []
for seed in range(1, 31):
    cex = gen(seed)
    a, b = run(cex, pair['q1']), run(cex, pair['q2'])
    out.append(dict(seed=seed, n1=len(a), n2=len(b), multiset_equal=collections.Counter(a) == collections.Counter(b), ordered_equal=a == b))
summ = dict(seeds=len(out), nonempty=sum(1 for o in out if o['n1'] > 0), multiset_equal=sum(o['multiset_equal'] for o in out),
            ordered_equal=sum(o['ordered_equal'] for o in out), runs=out)
json.dump(summ, open(sys.argv[1], 'w', encoding='utf-8'), indent=1)
print({k: v for k, v in summ.items() if k != 'runs'})
