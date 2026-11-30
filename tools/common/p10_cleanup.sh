#!/bin/bash
# P10-scoped recovery: kills ONLY P10 E1 tool processes and P10 PostgreSQL sessions. Never touches other workloads or the VM.
PAT='tools/[s]qlwitness|tools/[l]asso|tools/[q]ed/|tools/[s]qlsolver|p10[t]ools|[s]qlsolver\.jar|[S]qlSolverDriver|[q]ed-prover|[q]ed-parser'
pids=$(pgrep -f "$PAT" | grep -v -w -e $$ -e $PPID)
[ -n "$pids" ] && echo "killing P10 pids: $pids" && kill -9 $pids 2>/dev/null
service postgresql status >/dev/null 2>&1 || service postgresql start
psql -d postgres -tAc "select pg_terminate_backend(pid) from pg_stat_activity where datname like 'p10%' and pid<>pg_backend_pid()" >/dev/null 2>&1
psql -d postgres -tAc "select 1" >/dev/null 2>&1 || service postgresql restart
echo cleanup_done
