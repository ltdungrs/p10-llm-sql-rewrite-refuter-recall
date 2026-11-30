#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Replay refuter counterexamples on PostgreSQL 16 with the true TPC-DS/DSB DDL.

python3 e1/tools/replay/replay_pg.py --pairs <jsonl> --results <tool results.jsonl> --out <replay.jsonl>
"""
import argparse
import json
import os
import re
import sys
from collections import Counter
from decimal import Decimal

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "common"))
import e1common as C  # noqa: E402

NUM_PLACES = Decimal("0.000001")


def strip_literals(sql):
    sql = re.sub(r"'(?:[^']|'')*'", "''", sql)
    sql = re.sub(r"--[^\n]*", " ", sql)
    return re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)


def top_level(sql):
    s = strip_literals(sql)
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r"\([^()]*\)", " ", s)
    return s.lower()


def has_order_by(sql):
    return re.search(r"\border\s+by\b", top_level(sql)) is not None


def limit_value(sql):
    t = top_level(sql)
    m = re.search(r"\blimit\s+(\d+)", t) or re.search(r"\bfetch\s+(?:first|next)\s+(\d+)", t)
    if m:
        return int(m.group(1))
    if re.search(r"\blimit\b|\bfetch\s+(?:first|next)\b|\btop\b", t):
        return -1
    return None


def norm_val(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, (int, float, Decimal)):
        d = Decimal(str(v)) if not isinstance(v, Decimal) else v
        try:
            d = d.quantize(NUM_PLACES)
        except Exception:
            pass
        d = d.normalize()
        return "N:" + format(d, "f") if d == d else "N:nan"
    return "S:" + str(v)


def norm_rows(rows):
    return [tuple(norm_val(v) for v in r) for r in rows]


def sort_key(row):
    return tuple(("" if v is None else str(v)) for v in row)


def insert_rows(cur, tables, ddl_tables, reverse=False):
    known = {t["name"]: {c[0] for c in t["columns"]} for t in ddl_tables}
    n = 0
    for tname, rows in tables.items():
        t = tname.lower()
        if t not in known:
            raise ValueError(f"counterexample table '{tname}' not in DDL")
        seq = list(reversed(rows)) if reverse else list(rows)
        for row in seq:
            cols = [c.lower() for c in row.keys()]
            bad = [c for c in cols if c not in known[t]]
            if bad:
                raise ValueError(f"column(s) {bad} not in DDL table {t}")
            if not cols:
                cur.execute(f'INSERT INTO "{t}" DEFAULT VALUES')
            else:
                ph = ",".join(["%s"] * len(cols))
                cur.execute(f'INSERT INTO "{t}" ({",".join(chr(34) + c + chr(34) for c in cols)}) VALUES ({ph})',
                            [row[k] for k in row.keys()])
            n += 1
    return n


def run_on_instance(conn, schema, ddl_text, ddl_tables, cex_tables, queries, reverse, timeout_ms):
    C.fresh_schema(conn, schema, ddl_text)
    cur = conn.cursor()
    cur.execute(f'SET search_path TO "{schema}"')
    try:
        insert_rows(cur, cex_tables, ddl_tables, reverse=reverse)
        conn.commit()
    except Exception as e:
        conn.rollback()
        return {"insert_error": C.short(e, 250)}
    out = {}
    for tag, q in queries:
        try:
            cur.execute(f'SET search_path TO "{schema}"')
            cur.execute(f"SET statement_timeout = {int(timeout_ms)}")
            cur.execute(q.strip().rstrip(";"))
            out[tag] = {"rows": norm_rows(cur.fetchall())}
            conn.commit()
        except Exception as e:
            conn.rollback()
            out[tag] = {"error": C.short(e, 200)}
    cur.close()
    return out


def classify(pair, cex_tables, conn, ddl_text, ddl_tables, timeout_ms):
    q1, q2 = pair["q1"], pair["q2"]
    schema = "replay_" + re.sub(r"\W", "_", str(pair["pair_id"]))[:40] + "_%d" % os.getpid()
    try:
        fwd = run_on_instance(conn, schema, ddl_text, ddl_tables, cex_tables, [("q1", q1), ("q2", q2)], False, timeout_ms)
        if "insert_error" in fwd:
            return "REPLAY_ERROR", "counterexample not loadable under the replay DDL: " + fwd["insert_error"]
        e1, e2 = fwd["q1"].get("error"), fwd["q2"].get("error")
        if e1 or e2:
            if e1 and e2:
                return "REPLAY_ERROR", f"both queries error: q1={e1} | q2={e2}"
            return "REPLAY_ERROR", f"ERROR_ASYMMETRIC (one query errors on the instance): q1={e1} | q2={e2}"
        r1, r2 = fwd["q1"]["rows"], fwd["q2"]["rows"]
        ms_equal = Counter(r1) == Counter(r2)
        both_ordered = has_order_by(q1) and has_order_by(q2)
        list_equal = r1 == r2
        lim1, lim2 = limit_value(q1), limit_value(q2)
        binding = any(l is not None and (l < 0 or l <= max(len(r1), len(r2))) for l in (lim1, lim2))
        base = f"|r1|={len(r1)} |r2|={len(r2)} limit={lim1},{lim2} order_by={both_ordered}"
        if ms_equal and (not both_ordered or list_equal):
            return "NOT_CONFIRMED", base + "; results equal"
        rev = run_on_instance(conn, schema, ddl_text, ddl_tables, cex_tables, [("q1", q1), ("q2", q2)], True, timeout_ms)
        stable = ("insert_error" not in rev and not rev["q1"].get("error") and not rev["q2"].get("error")
                  and rev["q1"]["rows"] == r1 and rev["q2"]["rows"] == r2)
        if not ms_equal:
            if not binding:
                return "CONFIRMED", base + "; multisets differ"
            if stable:
                return "CONFIRMED", base + "; multisets differ under binding LIMIT, stable across reversed insertion order (limit_binding_stable)"
            return "UNSTABLE", base + "; multisets differ only under binding LIMIT and output changes with insertion order"
        if stable:
            return "CONFIRMED", base + "; multisets equal, ordered lists differ, stable across reversed insertion order (order_only)"
        return "UNSTABLE", base + "; multisets equal, ordered lists differ and depend on insertion order (ties)"
    finally:
        C.drop_schema(conn, schema)


def repair_tables(tables, ddl_tables):
    """Map every value into its column's domain under the TRUE DDL (addendum A2): truncate char/varchar(n) to n chars,
    round decimal(p,s) to s places and clamp to the largest representable magnitude, clamp integers to int32.
    The repaired instance is then loaded under the true DDL, so any confirmed difference is a schema-valid counterexample."""
    import decimal as D
    types = {t["name"]: {c: ty for c, ty, _ in t["columns"]} for t in ddl_tables}
    notnull = {t["name"]: [(c, ty) for c, ty, nn in t["columns"] if nn] for t in ddl_tables}

    def default(ty):
        if ty.startswith(("char", "varchar", "character")): return "0"
        if ty.startswith(("decimal", "numeric", "int", "integer")): return 0
        if ty.startswith("date"): return "2000-01-01"
        if ty.startswith("time"): return "00:00:00"
        return "0"
    out = {}
    for tname, rows in tables.items():
        ty = types.get(tname.lower(), {})
        nr = []
        for row in rows:
            row = dict(row)
            low = {k.lower(): k for k in row}
            for c, cty in notnull.get(tname.lower(), []):
                if c not in low:
                    row[c] = default(cty)
                elif row[low[c]] is None:
                    row[low[c]] = default(cty)
            r2 = {}
            for k, v in row.items():
                t = ty.get(k.lower(), "")
                if v is None:
                    r2[k] = v; continue
                m = re.match(r"(char|varchar|character)\((\d+)\)", t)
                if m:
                    r2[k] = str(v)[: int(m.group(2))]; continue
                m = re.match(r"(decimal|numeric)\((\d+),(\d+)\)", t)
                if m:
                    pz, sc = int(m.group(2)), int(m.group(3))
                    try:
                        x = D.Decimal(str(v)).quantize(D.Decimal(1).scaleb(-sc), rounding=D.ROUND_HALF_EVEN)
                        lim = D.Decimal(10) ** (pz - sc) - D.Decimal(1).scaleb(-sc)
                        r2[k] = str(max(-lim, min(lim, x)))
                    except Exception:
                        r2[k] = v
                    continue
                if t in ("int", "integer"):
                    try:
                        r2[k] = max(-2147483648, min(2147483647, int(float(v))))
                    except Exception:
                        r2[k] = v
                    continue
                r2[k] = v
            nr.append(r2)
        out[tname] = nr
    return out


def widened_ddl(ddl_tables):
    m = {"int": "bigint", "integer": "bigint", "decimal": "double precision", "numeric": "double precision",
         "char": "varchar(256)", "varchar": "varchar(256)", "date": "date", "time": "time"}
    out = []
    for t in ddl_tables:
        cols = [f'"{c}" {m.get(ty.split("(")[0], "varchar(256)")}' for c, ty, _ in t["columns"]]
        if t["pk"]:
            cols.append("primary key (" + ", ".join(f'"{c}"' for c in t["pk"]) + ")")
        out.append(f'create table "{t["name"]}" (' + ", ".join(cols) + ");")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pairs", required=True)
    ap.add_argument("--results", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--timeout", type=float, default=30, help="statement_timeout seconds per query")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--ddl-mode", choices=["true", "widened", "repaired"], default="true",
                    help="true = the real TPC-DS/DSB DDL (the only mode that counts for REFUTED); widened = DIAGNOSTIC "
                         "only: char/varchar(n) -> varchar(256), decimal -> double precision, int -> bigint "
                         "(the column types SQLWitness itself creates)")
    a = ap.parse_args()
    pairs = {p["pair_id"]: p for p in C.load_pairs(a.pairs)}
    ddl_text = C.read_ddl()
    ddl_tables = C.parse_ddl(ddl_text)
    if a.ddl_mode == "widened":
        ddl_text = widened_ddl(ddl_tables)
    if not a.resume and os.path.exists(a.out):
        os.remove(a.out)
    done = set()
    if a.resume and os.path.exists(a.out):
        with open(a.out, encoding="utf-8") as f:
            for line in f:
                try:
                    r = json.loads(line)
                    done.add((r["pair_id"], r["tool"]))
                except Exception:
                    pass
    conn = C.pg_connect()
    counts = Counter()
    with open(a.results, encoding="utf-8") as f:
        results = [json.loads(l) for l in f if l.strip()]
    for res in results:
        if res.get("verdict") != "NEQ":
            continue
        key = (res["pair_id"], res.get("tool"))
        if key in done:
            continue
        pair = pairs.get(res["pair_id"])
        if pair is None:
            rec = {"pair_id": res["pair_id"], "tool": res.get("tool"), "replay": "REPLAY_ERROR", "detail": "pair_id not in --pairs"}
        elif not res.get("counterexample") or "tables" not in res["counterexample"]:
            rec = {"pair_id": res["pair_id"], "tool": res.get("tool"), "replay": "REPLAY_ERROR", "detail": "NEQ without counterexample tables"}
        else:
            try:
                cex_t = res["counterexample"]["tables"]
                if a.ddl_mode == "repaired":
                    cex_t = repair_tables(cex_t, ddl_tables)
                verdict, detail = classify(pair, cex_t, conn, ddl_text, ddl_tables, a.timeout * 1000)
            except Exception as e:
                try:
                    conn.close()
                except Exception:
                    pass
                conn = C.pg_connect()
                verdict, detail = "REPLAY_ERROR", "harness exception: " + C.short(e, 250)
            rec = {"pair_id": res["pair_id"], "tool": res.get("tool"), "replay": verdict, "detail": C.short(detail, 400)}
        rec["ddl_mode"] = a.ddl_mode
        counts[rec["replay"]] += 1
        C.append_jsonl(a.out, rec)
        print(json.dumps(rec, ensure_ascii=False), flush=True)
    conn.close()
    print("replay summary:", dict(counts), flush=True)


if __name__ == "__main__":
    main()
