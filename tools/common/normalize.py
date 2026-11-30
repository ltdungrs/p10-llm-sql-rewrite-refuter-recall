# Semantics-preserving PostgreSQL -> ANSI/Calcite surface normalization, applied identically to q1 and q2, PROVER INPUT ONLY.
# Refuters and the PostgreSQL replay always use the original SQL.
# Rules (each is a pure syntax change with no effect on query results in PostgreSQL 16):
#   N1  "AS [NOT] MATERIALIZED (" in a CTE -> "AS ("      (planner hint only)
#   N2  expr::type -> CAST(expr AS type) for simple operands (identifier, literal, parenthesised group)
#   N3  interval 'N unit' / interval 'N units' -> INTERVAL 'N' UNIT
#   N4  trailing ';' removed
# Usage: python -I normalize.py <in.jsonl> <out.jsonl>   (adds q1n, q2n, norm_rules)
import json, re, sys

N1 = re.compile(r'\bAS\s+(NOT\s+)?MATERIALIZED\s*\(', re.I)
N3 = re.compile(r"\binterval\s+'\s*(\d+)\s*(day|month|year|hour|minute|second)s?\s*'", re.I)
N2 = re.compile(r"((?:'[^']*')|(?:\b[\w.]+\b)|(?:\([^()]*\)))::\s*([a-z_]+(?:\s*\(\s*\d+(?:\s*,\s*\d+)?\s*\))?)", re.I)


def norm(q):
    used = []
    s = q.strip()
    s2 = N1.sub('AS (', s)
    if s2 != s: used.append('N1')
    s = s2
    s2 = N3.sub(lambda m: "INTERVAL '%s' %s" % (m.group(1), m.group(2).upper()), s)
    if s2 != s: used.append('N3')
    s = s2
    for _ in range(5):
        s2 = N2.sub(lambda m: 'CAST(%s AS %s)' % (m.group(1), m.group(2)), s)
        if s2 == s: break
        if 'N2' not in used: used.append('N2')
        s = s2
    s2 = s.rstrip().rstrip(';').rstrip()
    if s2 != s: used.append('N4')
    return s2, used


if __name__ == '__main__':
    with open(sys.argv[2], 'w', encoding='utf-8', newline='\n') as fo:
        n = 0; k = 0
        for l in open(sys.argv[1], encoding='utf-8'):
            if not l.strip(): continue
            r = json.loads(l); a, u1 = norm(r['q1']); b, u2 = norm(r['q2'])
            r['q1n'], r['q2n'], r['norm_rules'] = a, b, sorted(set(u1 + u2))
            n += 1; k += bool(r['norm_rules'])
            fo.write(json.dumps(r, ensure_ascii=False) + '\n')
    print(sys.argv[1], 'pairs', n, 'normalized', k)
