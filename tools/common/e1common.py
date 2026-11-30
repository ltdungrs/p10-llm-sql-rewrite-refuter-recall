# -*- coding: utf-8 -*-
"""Shared helpers for the E1 refuter wrappers and the PostgreSQL replay harness (run inside WSL)."""
import json
import os
import re
import signal
import subprocess
import time

E1_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PG_DDL = os.path.join(E1_DIR, "data", "schema_dsb_logos.sql")
PG_DSN = os.environ.get("P10_PGDSN", "dbname=p10e1 host=/var/run/postgresql")


def load_pairs(path, limit=None):
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                out.append(json.loads(line))
                if limit and len(out) >= limit:
                    break
    return out


def done_ids(out_path):
    ids = set()
    if os.path.exists(out_path):
        with open(out_path, encoding="utf-8") as f:
            for line in f:
                try:
                    ids.add(json.loads(line)["pair_id"])
                except Exception:
                    pass
    return ids


def append_jsonl(path, rec):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        f.flush()
        os.fsync(f.fileno())


def short(s, n=300):
    s = " ".join(str(s).split())
    return s if len(s) <= n else s[: n - 3] + "..."


def read_ddl(path=PG_DDL):
    with open(path, encoding="utf-8") as f:
        return f.read()


def parse_ddl(ddl_text):
    """Return [{name, columns:[(col, type, not_null)], pk:[cols]}] from the plain TPC-DS CREATE TABLE DDL."""
    tables = []
    for m in re.finditer(r"create\s+table\s+(\w+)\s*\((.*?)\)\s*;", ddl_text, re.S | re.I):
        name, body = m.group(1).lower(), m.group(2)
        cols, pk = [], []
        for raw in re.split(r",\s*\n", body):
            line = raw.strip().rstrip(",")
            if not line:
                continue
            pkm = re.match(r"primary\s+key\s*\(([^)]*)\)", line, re.I)
            if pkm:
                pk = [c.strip().lower() for c in pkm.group(1).split(",")]
                continue
            cm = re.match(r"(\w+)\s+([a-z]+(?:\s*\([0-9,\s]+\))?)(.*)$", line, re.I)
            if cm:
                cols.append((cm.group(1).lower(), cm.group(2).lower().replace(" ", ""), "not null" in cm.group(3).lower()))
        tables.append({"name": name, "columns": cols, "pk": pk})
    return tables


def pg_connect():
    import psycopg2
    return psycopg2.connect(PG_DSN)


def fresh_schema(conn, schema, ddl_text):
    cur = conn.cursor()
    cur.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
    cur.execute(f'CREATE SCHEMA "{schema}"')
    cur.execute(f'SET search_path TO "{schema}"')
    cur.execute(ddl_text)
    conn.commit()
    cur.close()


def drop_schema(conn, schema):
    try:
        conn.rollback()
        cur = conn.cursor()
        cur.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
        conn.commit()
        cur.close()
    except Exception:
        pass


def pg_precheck(q1, q2, ddl_text, timeout_ms=20000):
    """EXPLAIN both queries against the empty true DDL. Returns None if both are valid PostgreSQL, else the error text."""
    conn = pg_connect()
    schema = "precheck_%d" % os.getpid()
    try:
        fresh_schema(conn, schema, ddl_text)
        cur = conn.cursor()
        for tag, q in (("q1", q1), ("q2", q2)):
            try:
                cur.execute(f"SET statement_timeout = {int(timeout_ms)}")
                cur.execute("EXPLAIN " + q.strip().rstrip(";"))
                cur.fetchall()
            except Exception as e:
                conn.rollback()
                cur.execute(f'SET search_path TO "{schema}"')
                return f"{tag} rejected by PostgreSQL 16: {e}"
        return None
    finally:
        drop_schema(conn, schema)
        conn.close()


def sql_dataset_to_tables(dataset_sql, ddl_text):
    """Load INSERT statements into a scratch schema with the true DDL and read the rows back as {table: [row dict]}."""
    conn = pg_connect()
    schema = "cexload_%d" % os.getpid()
    try:
        fresh_schema(conn, schema, ddl_text)
        cur = conn.cursor()
        cur.execute(f'SET search_path TO "{schema}"')
        cur.execute(dataset_sql)
        tables = {}
        for t in parse_ddl(ddl_text):
            cur.execute(f'SELECT * FROM "{t["name"]}"')
            rows = cur.fetchall()
            if rows:
                cols = [d[0] for d in cur.description]
                tables[t["name"]] = [dict(zip(cols, r)) for r in rows]
        conn.rollback()
        return tables, None
    except Exception as e:
        conn.rollback()
        return None, short(e, 200)
    finally:
        drop_schema(conn, schema)
        conn.close()


def run_with_hard_timeout(cmd, stdin_text, hard_timeout, log_path, env=None):
    """Run cmd in its own process group under nice 10; kill the whole group on timeout. Returns (rc|None, elapsed)."""
    os.makedirs(os.path.dirname(log_path), exist_ok=True)
    t0 = time.time()
    with open(log_path, "w", encoding="utf-8", errors="replace") as log:
        p = subprocess.Popen(["nice", "-n", "10"] + cmd, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                             start_new_session=True, env=env, text=True)
        try:
            p.communicate(stdin_text, timeout=hard_timeout)
            return p.returncode, time.time() - t0
        except subprocess.TimeoutExpired:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except Exception:
                pass
            p.wait()
            return None, time.time() - t0


def tail_file(path, n=300):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            data = f.read()
        return short(data[-4000:], n)
    except Exception:
        return ""


def git_sha(path):
    try:
        return subprocess.check_output(["git", "-C", path, "rev-parse", "HEAD"], text=True).strip()
    except Exception:
        return "unknown"
