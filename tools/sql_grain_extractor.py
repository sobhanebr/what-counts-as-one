#!/usr/bin/env python3
"""Counted-table / predicate-table extractor for COUNT queries over a SQLite schema (standard library only).

What it reports for one SQL query and one schema:
  counted_table       the table whose rows the outer COUNT counts, from primary/foreign-key structure
                      (COUNT(DISTINCT x.k) -> table owning key k; a join -> its many-side table; EXISTS/IN semi-joins keep the counted table;
                      a one-row-per-key derived table -> that key's table); None when unresolved (never guessed)
  outer_form          COUNT_STAR | COUNT_DISTINCT | OTHER
  countstar_subform   for COUNT(*): DERIVED_ONE_ROW_PER_KEY | OUTER_JOIN | WHERE_IN_ON_KEY | WHERE_EXISTS | SINGLE_TABLE_FILTERED
  date_predicate_table  table owning the columns compared with ISO-date literals (the paper's "activity table"); None if absent or tied
  literal_predicate_table  table owning the most columns compared with any string/number literal (=, <>, <, >, LIKE, BETWEEN); None if tied
  grain_mismatch      counted_table != date_predicate_table (or literal_predicate_table when no date predicate), when both resolve

The analysis core is tools/grain_extractor_core.py, a byte copy of the extractor audited in the paper (528/528 counted tables recovered
on the panel). This wrapper adds: schema loading from a SQLite file (opened read-only, immutable), a BIRD/Spider tables.json entry, or
CREATE TABLE text; normalization of quoted identifiers ("a b", `a b`, [a b] -> a_b) in both schema and SQL; and the literal-predicate table.
Aliases must be written as alias.column for columns to be attributed (as in the panel and most benchmark gold SQL).

CLI:
  python3 tools/sql_grain_extractor.py --sql "SELECT COUNT(*) FROM ..." --sqlite path/to/db.sqlite
  python3 tools/sql_grain_extractor.py --sql-file q.sql --ddl schema.sql
  python3 tools/sql_grain_extractor.py --sql "..." --tables-json tables.json --db-id concert_singer
Module:
  from sql_grain_extractor import load_schema, extract
  extract(sql, load_schema(sqlite="db.sqlite"))
"""
from __future__ import annotations

import argparse
import collections
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import grain_extractor_core as core  # noqa: E402

_QUOTED = re.compile(r'"((?:[^"]|"")+)"|`([^`]+)`|\[([^\]]+)\]')


def _norm_ident(name: str) -> str:
    n = re.sub(r"[^A-Za-z0-9_]", "_", name.strip())
    return n if re.match(r"[A-Za-z_]", n) else "_" + n


def normalize_sql(sql: str) -> str:
    """Replace quoted identifiers by plain identifiers (spaces and symbols -> '_'); string literals are left alone."""
    out, i, n = [], 0, len(sql)
    while i < n:
        if sql[i] == "'":
            j = i + 1
            while j < n and not (sql[j] == "'" and (j + 1 >= n or sql[j + 1] != "'")):
                j += 2 if sql[j] == "'" else 1
            out.append(sql[i:j + 1]); i = j + 1; continue
        m = _QUOTED.match(sql, i)
        if m:
            out.append(_norm_ident((m.group(1) or m.group(2) or m.group(3)).replace('""', '"'))); i = m.end(); continue
        out.append(sql[i]); i += 1
    return "".join(out)


def _schema_from_parts(tables, cols, pks, fks):
    s = {}
    for t in tables:
        s[_norm_ident(t)] = {"cols": [_norm_ident(c) for c in cols.get(t, [])], "pk": _norm_ident(pks[t]) if pks.get(t) else None, "fks": {}}
    for t, c, rt, rc in fks:
        if _norm_ident(t) in s:
            s[_norm_ident(t)]["fks"][_norm_ident(c)] = (_norm_ident(rt), _norm_ident(rc))
    return s


def load_schema(sqlite: str | None = None, ddl: str | None = None, tables_json: str | None = None, db_id: str | None = None, tables_entry: dict | None = None) -> dict:
    """Schema as {table: {"cols": [...], "pk": single-column primary key or None, "fks": {col: (ref_table, ref_col)}}}."""
    if sqlite:
        con = sqlite3.connect(f"file:{Path(sqlite).resolve()}?mode=ro&immutable=1", uri=True)
        try:
            names = [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
            cols, pks, fks = {}, {}, []
            for t in names:
                info = con.execute(f"PRAGMA table_info('{t.replace(chr(39), chr(39) * 2)}')").fetchall()
                cols[t] = [r[1] for r in info]
                keyed = [r for r in info if r[5]]
                pks[t] = keyed[0][1] if len(keyed) == 1 else None
                for r in con.execute(f"PRAGMA foreign_key_list('{t.replace(chr(39), chr(39) * 2)}')").fetchall():
                    ref_col = r[4]
                    if ref_col is None:          # FK to the referenced table's primary key
                        ref_info = con.execute(f"PRAGMA table_info('{r[2].replace(chr(39), chr(39) * 2)}')").fetchall()
                        k = [x[1] for x in ref_info if x[5]]; ref_col = k[0] if len(k) == 1 else None
                    if ref_col: fks.append((t, r[3], r[2], ref_col))
        finally:
            con.close()
        return _schema_from_parts(names, cols, pks, fks)
    if tables_json or tables_entry:
        d = tables_entry or next(x for x in json.loads(Path(tables_json).read_text(encoding="utf-8")) if x["db_id"] == db_id)
        tn, cn = d["table_names_original"], d["column_names_original"]
        cols = collections.defaultdict(list)
        for ti, c in cn:
            if ti >= 0: cols[tn[ti]].append(c)
        pks = {}
        for pk in d["primary_keys"]:
            if isinstance(pk, int): pks[tn[cn[pk][0]]] = cn[pk][1]
        fks = [(tn[cn[a][0]], cn[a][1], tn[cn[b][0]], cn[b][1]) for a, b in d["foreign_keys"]]
        return _schema_from_parts(tn, cols, pks, fks)
    if ddl is not None:
        return parse_ddl(ddl)
    raise ValueError("give one of sqlite=, tables_json= with db_id=, or ddl=")


def _split_top(body: str):
    parts, depth, cur, q = [], 0, [], None
    for ch in body:
        if q:
            cur.append(ch); q = None if ch == q else q; continue
        if ch in "'\"`": q = ch
        elif ch == "(": depth += 1
        elif ch == ")": depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
    if "".join(cur).strip(): parts.append("".join(cur).strip())
    return parts


def parse_ddl(ddl: str) -> dict:
    """CREATE TABLE text (any layout): column-level and table-level PRIMARY KEY / FOREIGN KEY ... REFERENCES are both read."""
    text = normalize_sql(ddl)
    tables, cols, pks, fks = [], {}, {}, []
    for m in re.finditer(r"CREATE\s+TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?(\w+)\s*\(", text, re.I):
        t = m.group(1); i = m.end(); depth = 1; j = i
        while j < len(text) and depth:
            depth += text[j] == "("; depth -= text[j] == ")"; j += 1
        tables.append(t); cols[t] = []; keyed = []
        for item in _split_top(text[i:j - 1]):
            head = item.split()[0].upper() if item.split() else ""
            if head in ("PRIMARY", "CONSTRAINT", "FOREIGN", "UNIQUE", "CHECK"):
                pk = re.search(r"PRIMARY\s+KEY\s*\(([^)]*)\)", item, re.I)
                if pk: keyed += [c.strip() for c in pk.group(1).split(",")]
                fk = re.search(r"FOREIGN\s+KEY\s*\(([^)]*)\)\s*REFERENCES\s+(\w+)\s*(?:\(([^)]*)\))?", item, re.I)
                if fk:
                    lc = [c.strip() for c in fk.group(1).split(",")]; rc = [c.strip() for c in (fk.group(3) or "").split(",") if c.strip()]
                    if len(lc) == 1: fks.append((t, lc[0], fk.group(2), rc[0] if rc else None))
                continue
            c = item.split()[0]; cols[t].append(c)
            if re.search(r"\bPRIMARY\s+KEY\b", item, re.I): keyed.append(c)
            ref = re.search(r"REFERENCES\s+(\w+)\s*(?:\((\w+)\))?", item, re.I)
            if ref: fks.append((t, c, ref.group(1), ref.group(2)))
        pks[t] = keyed[0] if len(keyed) == 1 else None
    fks = [(t, c, rt, rc if rc else pks.get(rt)) for t, c, rt, rc in fks]
    return _schema_from_parts(tables, cols, pks, [x for x in fks if x[3]])


_CMP = {"=", "<>", "!=", ">=", "<=", "<", ">"}


def literal_predicate_table(q) -> str | None:
    count = collections.Counter()
    for sq in core._all_queries(q):
        toks = sq.clauses["WHERE"] + sq.clauses["HAVING"] + [t for it in sq.items for t in it[3]]
        for p, a, c in core.colrefs(toks):
            nxt = toks[p + 3:p + 6]
            if len(nxt) > 1 and nxt[1][0] in ("str", "num") and ((nxt[0][0] == "op" and nxt[0][1] in _CMP) or (nxt[0][0] == "id" and nxt[0][1].upper() == "LIKE") or nxt[0] == ("kw", "BETWEEN")):
                t = core.table_of(sq, a)
                if t: count[t] += 1
    if not count: return None
    best = max(count.values()); top = [t for t, n in count.items() if n == best]
    return top[0] if len(top) == 1 else None


def extract(sql: str, schema: dict) -> dict:
    s = normalize_sql(sql.strip().rstrip(";"))
    a = core.analyse(s, schema)
    q, _ = core.parse_query(core.tokenize(s), 0)
    lit = literal_predicate_table(q)
    ref = a["activity_sql"] or lit
    return {"counted_table": a["counted_table"], "outer_form": a["outer_form"], "countstar_subform": a["countstar_subform"],
            "date_predicate_table": a["activity_sql"], "literal_predicate_table": lit,
            "grain_mismatch": None if a["counted_table"] is None or ref is None else a["counted_table"] != ref}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--sql"); g.add_argument("--sql-file")
    h = ap.add_mutually_exclusive_group(required=True)
    h.add_argument("--sqlite"); h.add_argument("--ddl", help="file with CREATE TABLE statements"); h.add_argument("--tables-json")
    ap.add_argument("--db-id", help="with --tables-json")
    a = ap.parse_args(argv)
    sql = a.sql if a.sql is not None else Path(a.sql_file).read_text(encoding="utf-8")
    schema = load_schema(sqlite=a.sqlite, ddl=Path(a.ddl).read_text(encoding="utf-8") if a.ddl else None, tables_json=a.tables_json, db_id=a.db_id)
    print(json.dumps(extract(sql, schema), indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
