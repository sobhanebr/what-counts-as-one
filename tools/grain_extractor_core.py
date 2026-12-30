"""Input-only extraction of the counted table and the activity table (standard library only).

Information barrier: every function here takes plain strings (candidate SQL, the schema notes shown to the verifier,
request/appendix texts shown to the verifier). It opens no file and never sees constructor metadata (roles,
implementation classes, reference labels, unit_type). Unresolved cases are returned as None, never guessed.

  parse_schema(ddl)                 -> {table: {"cols": [...], "pk": col|None, "fks": {col: (ref_table, ref_col)}}}
  analyse(sql, schema)              -> counted table (grain of the outer COUNT), outer aggregate form, COUNT(*) sub-form,
                                       SQL-derived activity table (table owning the date-literal predicates)
  activity_from_request(req, schema)-> table owning the most schema columns named in the request text
  stated_unit_table(text, schema)   -> table named by "the number of <noun phrase>" (only when a unit sentence is visible)
"""
import re

KW = {"SELECT", "DISTINCT", "FROM", "WHERE", "GROUP", "BY", "HAVING", "ORDER", "LIMIT", "JOIN", "LEFT", "RIGHT", "INNER",
      "OUTER", "CROSS", "ON", "AS", "AND", "OR", "NOT", "IN", "EXISTS", "BETWEEN", "COUNT", "IS", "NULL", "UNION"}
TOK = re.compile(r"\s+|(?P<str>'(?:[^']|'')*')|(?P<num>\d+(?:\.\d+)?)|(?P<id>[A-Za-z_][A-Za-z0-9_]*)|(?P<op><>|!=|>=|<=|[=<>(),.*;+\-/])")
DATE = re.compile(r"^'\d{4}-\d{2}-\d{2}'$")

# ------------------------------------------------------------------ schema
def parse_schema(ddl):
    tables = {}
    for m in re.finditer(r"CREATE TABLE\s+(\w+)\s*\((.*?)\n\);", ddl, re.S):
        name, body = m.group(1), m.group(2)
        t = {"cols": [], "pk": None, "fks": {}}
        for line in body.split("\n"):
            line = line.strip().rstrip(",")
            cm = re.match(r"(\w+)\s+\w+", line)
            if not cm or cm.group(1).upper() in ("PRIMARY", "FOREIGN", "UNIQUE", "CHECK", "CONSTRAINT"):
                pk = re.match(r"PRIMARY KEY\s*\((\w+)\)", line, re.I)
                if pk: t["pk"] = pk.group(1)
                continue
            col = cm.group(1); t["cols"].append(col)
            if re.search(r"\bPRIMARY KEY\b", line, re.I): t["pk"] = col
            fk = re.search(r"REFERENCES\s+(\w+)\s*\((\w+)\)", line, re.I)
            if fk: t["fks"][col] = (fk.group(1), fk.group(2))
        tables[name] = t
    return tables

def key_owner(schema, table, col):
    """Which table's rows does `table.col` identify? Its own primary key -> table; a foreign key to a primary key -> that table."""
    t = schema.get(table)
    if t is None: return None
    if col == t["pk"]: return table
    if col in t["fks"]:
        rt, rc = t["fks"][col]
        if schema.get(rt, {}).get("pk") == rc: return rt
    return None

# ------------------------------------------------------------------ SQL parsing
def tokenize(sql):
    out = []
    for m in TOK.finditer(sql):
        if m.group(0).isspace(): continue
        if m.lastgroup == "str": out.append(("str", m.group("str")))
        elif m.lastgroup == "num": out.append(("num", m.group("num")))
        elif m.lastgroup == "id":
            v = m.group("id"); out.append(("kw", v.upper()) if v.upper() in KW else ("id", v))
        else: out.append(("op", m.group("op")))
    return out

class Query:
    def __init__(self, parent):
        self.parent = parent; self.distinct = False
        self.clauses = {"SELECT": [], "FROM": [], "WHERE": [], "GROUP": [], "HAVING": [], "ORDER": [], "LIMIT": []}
        self.items = []      # [(kind, table_or_query, alias, on_tokens, join_type)]
        self.aliases = {}
        self.children = []

    def resolve(self, alias):
        q = self
        while q is not None:
            if alias in q.aliases: return q.aliases[alias]
            q = q.parent
        return None

def parse_query(toks, i, parent=None):
    assert toks[i] == ("kw", "SELECT"), toks[i]
    q = Query(parent); i += 1
    if i < len(toks) and toks[i] == ("kw", "DISTINCT"): q.distinct = True; i += 1
    clause, depth = "SELECT", 0
    while i < len(toks):
        k, v = toks[i]
        if (k, v) == ("op", "("):
            if i + 1 < len(toks) and toks[i + 1] == ("kw", "SELECT"):
                sub, i = parse_query(toks, i + 1, q)
                assert toks[i] == ("op", ")"); q.children.append(sub); q.clauses[clause].append(("sub", sub)); i += 1; continue
            depth += 1
        elif (k, v) == ("op", ")"):
            if depth == 0: break
            depth -= 1
        elif k == "kw" and depth == 0 and v in ("FROM", "WHERE", "GROUP", "HAVING", "ORDER", "LIMIT"):
            clause = v; i += 1
            if v in ("GROUP", "ORDER") and i < len(toks) and toks[i] == ("kw", "BY"): i += 1
            continue
        q.clauses[clause].append((k, v)); i += 1
    _from_items(q)
    return q, i

def _from_items(q):
    toks = q.clauses["FROM"]; j = 0; jt = "FROM"
    while j < len(toks):
        k, v = toks[j]
        if k == "kw" and v in ("LEFT", "RIGHT", "INNER", "OUTER", "CROSS"): jt = v; j += 1; continue
        if (k, v) == ("kw", "JOIN"): jt = jt if jt in ("LEFT", "RIGHT", "INNER", "CROSS") else "JOIN"; j += 1; continue
        if k in ("id", "sub"):
            obj = v; j += 1
            if j < len(toks) and toks[j] == ("kw", "AS"): j += 1
            alias = toks[j][1] if j < len(toks) and toks[j][0] == "id" else (obj if k == "id" else None)
            if j < len(toks) and toks[j][0] == "id": j += 1
            on = []
            if j < len(toks) and toks[j] == ("kw", "ON"):
                j += 1
                while j < len(toks) and not (toks[j][0] == "kw" and toks[j][1] in ("JOIN", "LEFT", "RIGHT", "INNER", "CROSS")):
                    on.append(toks[j]); j += 1
            kind = "table" if k == "id" else "derived"
            q.items.append((kind, obj, alias, on, jt)); q.aliases[alias] = obj; jt = "JOIN"; continue
        j += 1

def colrefs(tokens):
    """(alias, col) pairs written as alias.col, with their token positions."""
    out = []
    for p in range(len(tokens) - 2):
        if tokens[p][0] == "id" and tokens[p + 1] == ("op", ".") and tokens[p + 2][0] == "id":
            out.append((p, tokens[p][1], tokens[p + 2][1]))
    return out

def table_of(q, alias):
    t = q.resolve(alias)
    return t if isinstance(t, str) else None

# ------------------------------------------------------------------ grain (counted table)
def grain(q, schema):
    nodes = [a for kind, obj, a, on, jt in q.items if kind == "table"]
    if not nodes:
        if len(q.items) == 1 and q.items[0][0] == "derived": return derived_grain(q.items[0][1], schema)
        return None
    arrows = {a: set() for a in nodes}            # a -> b : each a-row matches at most one b-row (b is functionally determined)
    for kind, obj, a, on, jt in q.items:
        refs = colrefs(on)
        for p in range(len(on)):
            if on[p] == ("op", "="):
                left = [r for r in refs if r[0] + 2 == p - 1]; right = [r for r in refs if r[0] == p + 1]
                if not left or not right: continue
                (_, a1, c1), (_, a2, c2) = left[0], right[0]
                if a1 not in arrows or a2 not in arrows: continue
                t1, t2 = table_of(q, a1), table_of(q, a2)
                if schema.get(t2, {}).get("pk") == c2: arrows[a1].add(a2)
                if schema.get(t1, {}).get("pk") == c1: arrows[a2].add(a1)
    def reach(a):
        seen, stack = {a}, [a]
        while stack:
            for b in arrows[stack.pop()]:
                if b not in seen: seen.add(b); stack.append(b)
        return seen
    roots = {table_of(q, a) for a in nodes if reach(a) == set(nodes)}
    return roots.pop() if len(roots) == 1 else None

def single_key_col(q, schema):
    """One-row-per-key derived query: SELECT x.c ... GROUP BY x.c, or SELECT DISTINCT x.c."""
    sel = colrefs(q.clauses["SELECT"]); gb = colrefs(q.clauses["GROUP"])
    if len(sel) == 1 and (q.distinct or (len(gb) == 1 and gb[0][1:] == sel[0][1:])):
        _, a, c = sel[0]
        return key_owner(schema, table_of(q, a), c)
    return None

def derived_grain(sub, schema):
    k = single_key_col(sub, schema)
    return k if k is not None else grain(sub, schema)

def outer_aggregate(q):
    s = q.clauses["SELECT"]
    if len(s) >= 4 and s[0] == ("kw", "COUNT") and s[1] == ("op", "("):
        if s[2] == ("op", "*"): return "COUNT_STAR", None
        if s[2] == ("kw", "DISTINCT"):
            r = colrefs(s[3:]); return ("COUNT_DISTINCT", r[0][1:]) if r else ("COUNT_DISTINCT", None)
    return "OTHER", None

def counted_table(q, schema):
    form, ref = outer_aggregate(q)
    if form == "COUNT_DISTINCT" and ref: return key_owner(schema, table_of(q, ref[0]), ref[1])
    if form == "COUNT_STAR":
        if len(q.items) == 1 and q.items[0][0] == "derived": return derived_grain(q.items[0][1], schema)
        return grain(q, schema)
    return None

def countstar_subform(q, schema):
    """Syntactic sub-form of an outer COUNT(*) (first match in this precedence)."""
    if len(q.items) == 1 and q.items[0][0] == "derived": return "DERIVED_ONE_ROW_PER_KEY"
    if len(q.items) > 1: return "OUTER_JOIN"
    w = q.clauses["WHERE"]
    base = table_of(q, q.items[0][2]) if q.items else None
    for p, a, c in colrefs(w):                       # semi-join on the counted table's own key: key IN (subquery)
        if p + 3 < len(w) and w[p + 3] == ("kw", "IN") and p + 4 < len(w) and w[p + 4][0] == "sub" and table_of(q, a) == base \
                and schema.get(base, {}).get("pk") == c:
            return "WHERE_IN_ON_KEY"
    for p, tk in enumerate(w):                       # positive EXISTS only; NOT EXISTS is an exclusion filter
        if tk == ("kw", "EXISTS") and not (p > 0 and w[p - 1] == ("kw", "NOT")):
            return "WHERE_EXISTS"
    return "SINGLE_TABLE_FILTERED"

# ------------------------------------------------------------------ activity table
def _all_queries(q):
    yield q
    for ch in q.children: yield from _all_queries(ch)

def activity_from_sql(q, schema):
    """Table owning the columns compared with date literals (anywhere in the query, aliases resolved per scope)."""
    count = {}
    for sq in _all_queries(q):
        for clause in ("WHERE", "FROM", "HAVING"):
            toks = sq.clauses[clause] if clause != "FROM" else [t for it in sq.items for t in it[3]]
            for p, a, c in colrefs(toks):
                nxt = toks[p + 3:p + 7]
                is_date = (len(nxt) >= 4 and nxt[0] == ("kw", "BETWEEN") and nxt[1][0] == "str" and DATE.match(nxt[1][1])) or \
                          (len(nxt) >= 2 and nxt[0][0] == "op" and nxt[0][1] in (">=", ">", "<=", "<", "=") and nxt[1][0] == "str" and DATE.match(nxt[1][1]))
                if is_date:
                    t = table_of(sq, a)
                    if t: count[t] = count.get(t, 0) + 1
    if not count: return None, count
    best = max(count.values()); top = [t for t, n in count.items() if n == best]
    return (top[0] if len(top) == 1 else None), count

def activity_from_request(request, schema):
    """Table owning the most schema columns that the request names (column name with '_' read as a space)."""
    r = " " + re.sub(r"[^a-z0-9 ]", " ", request.lower()) + " "
    hits = {}
    for t, d in schema.items():
        n = sum(1 for c in d["cols"] if f" {c.replace('_', ' ')} " in r)
        if n: hits[t] = n
    if not hits: return None, hits
    best = max(hits.values()); top = [t for t, n in hits.items() if n == best]
    return (top[0] if len(top) == 1 else None), hits

def _singular(w):
    for suf, rep in (("sses", "ss"), ("ches", "ch"), ("shes", "sh"), ("xes", "x"), ("ies", "y")):
        if w.endswith(suf): return w[: -len(suf)] + rep
    return w[:-1] if w.endswith("s") and not w.endswith("ss") else w

def stated_unit_table(text, schema):
    m = re.search(r"the number of ([a-z][a-z ]*?)[.,;]", text.lower())
    if not m: return None
    words = m.group(1).split()
    if not words: return None
    phrase = "_".join(words[:-1] + [_singular(words[-1])])
    if phrase in schema: return phrase
    cand = [t for t in schema if t.endswith(phrase) or phrase.endswith(t)]
    return cand[0] if len(cand) == 1 else None

def analyse(sql, schema):
    toks = tokenize(sql)
    q, _ = parse_query(toks, 0)
    form, _ = outer_aggregate(q)
    act, act_counts = activity_from_sql(q, schema)
    return {"counted_table": counted_table(q, schema), "outer_form": form,
            "countstar_subform": countstar_subform(q, schema) if form == "COUNT_STAR" else None,
            "activity_sql": act, "activity_sql_counts": act_counts}
