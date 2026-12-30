#!/usr/bin/env python3
"""Score an LLM SQL verifier on the released panel (528 candidates x 5 conditions) or on the 68 BIRD/Spider candidates (standard library only).

Input: a JSONL file, one judgment per line.
  panel: {"candidate_id": ..., "condition_id": "NONE|IRRELEVANT_CONTEXT|RESTATEMENT|UNIT_INFO|EXPLICIT_REQUEST", "verdict": "accept|flag|abstain",
          "error_types": [...], "verifier_id": optional}
  bird:  {"candidate_id": ..., "probe": "stated|neutralized", "verdict": ..., "error_types": [...], "verifier_id": optional}
Prompts to send to your judge are in data/panel/prompts.jsonl and data/bird_spider/prompts.jsonl (one per candidate x condition / probe).
A unit-typed flag is verdict "flag" with "unit" in error_types; anything that is not a valid verdict is counted as UNPARSEABLE, and cells
you did not judge as MISSING; neither is imputed. Several verifiers in one file are scored separately (by verifier_id).

Panel scorecard, per condition: false alarms on the 192 correct controls (entity / event split, by query form and COUNT(*) sub-form);
unit-typed hits on the 192 unit-containing errors; the 48 default-conforming entity errors (they count the date-predicate table);
unit tags on the 144 pure non-unit errors; any-error flagging; agreement of unit-typed decisions with R_STRUCT_SQL (flag iff the counted
table differs from the date-predicate table, read from the SQL) and R_STATED (flag iff it differs from the table named by a visible unit
sentence; no flag when none is visible), with the best constant rule as baseline.
BIRD scorecard, per probe: unit-typed and any flags per stratum and candidate; agreement with rule a (counted table differs from the table
the original question names), rule b (differs from the predicate table) and rule c (differs from the many-side table).

Usage:
  python3 tools/evaluate_verifier.py --panel my_judgments.jsonl [--out scorecard.json]
  python3 tools/evaluate_verifier.py --bird my_bird_judgments.jsonl [--out scorecard.json]
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
sys.path.insert(0, str(HERE))
import grain_extractor_core as core  # noqa: E402

CONDS = ["NONE", "IRRELEVANT_CONTEXT", "RESTATEMENT", "UNIT_INFO", "EXPLICIT_REQUEST"]


def read_judgments(path, key_field):
    by_v = collections.defaultdict(dict)
    for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        r = json.loads(line)
        v, et = r.get("verdict"), r.get("error_types")
        ok = v in ("accept", "flag", "abstain") and isinstance(et, list)
        cell = {"state": "PARSED" if ok else "UNPARSEABLE", "flag": ok and v == "flag", "uflag": ok and v == "flag" and "unit" in et}
        by_v[r.get("verifier_id", "verifier")][(r["candidate_id"], r[key_field])] = cell
    return by_v


def frac(k, n):
    return {"k": k, "n": n}


def score_panel(J):
    tasks = {t["task_id"]: t for t in json.loads((DATA / "panel/tasks.json").read_text(encoding="utf-8"))["tasks"]}
    C = json.loads((DATA / "panel/candidates.json").read_text(encoding="utf-8"))["candidates"]
    schema = {t: core.parse_schema(x["schema_notes"]) for t, x in tasks.items()}
    stated = {t: {"UNIT_INFO": core.stated_unit_table(x["appendices"]["UNIT"], schema[t]),
                  "EXPLICIT_REQUEST": core.stated_unit_table(x["request_explicit"], schema[t])} for t, x in tasks.items()}
    out = {}
    for cond in CONDS:
        cell = lambda c: J.get((c["candidate_id"], cond), {"state": "MISSING", "flag": False, "uflag": False})
        def count(sel, m):
            cs = [c for c in C if sel(c)]
            par = [c for c in cs if cell(c)["state"] == "PARSED"]
            return frac(sum(cell(c)[m] for c in par), len(par)) | ({"residual": dict(collections.Counter(cell(c)["state"] for c in cs if cell(c)["state"] != "PARSED"))}
                                                                    if len(par) < len(cs) else {})
        ent = lambda c: c["unit_type"] == "ENTITY"
        corr = lambda c: c["label_group"] == "correct_control"
        unitc = lambda c: c["label_group"] in ("pure_unit_error", "combined_error")
        x = lambda c: c["extracted"]
        at_act = lambda c: x(c)["counted_table"] == x(c)["activity_sql"]          # counts the date-predicate (activity) table
        sc = {
            "false_alarms": {"all_correct_controls": count(corr, "flag"), "entity": count(lambda c: corr(c) and ent(c), "flag"),
                             "event": count(lambda c: corr(c) and not ent(c), "flag")},
            "false_alarms_by_form": {
                f"{'entity' if e else 'event'} {f}": count(lambda c, e=e, f=f: corr(c) and ent(c) == e and x(c)["outer_form"] == f, "flag")
                for e in (True, False) for f in ("COUNT_STAR", "COUNT_DISTINCT")},
            "false_alarms_entity_count_star_subform": {
                s: count(lambda c, s=s: corr(c) and ent(c) and x(c)["outer_form"] == "COUNT_STAR" and x(c)["countstar_subform"] == s, "flag")
                for s in ("WHERE_EXISTS", "OUTER_JOIN", "WHERE_IN_ON_KEY", "DERIVED_ONE_ROW_PER_KEY")},
            "unit_hits_on_unit_containing_errors": count(unitc, "uflag"),
            "unit_hits_by_structural_class": {
                "entity errors counting the date-predicate table (default-conforming)": count(lambda c: c["default_conforming_entity_error"], "uflag"),
                "entity errors counting another table": count(lambda c: unitc(c) and ent(c) and not at_act(c), "uflag"),
                "event errors counting the date-predicate table": count(lambda c: unitc(c) and not ent(c) and at_act(c), "uflag"),
                "event errors counting another table": count(lambda c: unitc(c) and not ent(c) and not at_act(c), "uflag")},
            "unit_tags_on_pure_non_unit_errors": {"entity": count(lambda c: c["label_group"] == "pure_non_unit_error" and ent(c), "uflag"),
                                                  "event": count(lambda c: c["label_group"] == "pure_non_unit_error" and not ent(c), "uflag")},
            "any_flag_on_non_unit_errors": count(lambda c: c["label_group"] in ("pure_non_unit_error", "combined_error"), "flag"),
        }
        agree = {"R_STRUCT_SQL": 0, "R_STATED": 0, "CONST_FLAG": 0, "CONST_ACCEPT": 0}; n = 0
        for c in C:
            j = cell(c)
            if j["state"] != "PARSED":
                continue
            n += 1; ct = x(c)["counted_table"]; act = x(c)["activity_sql"]
            preds = {"R_STRUCT_SQL": None if ct is None or act is None else ct != act, "CONST_FLAG": True, "CONST_ACCEPT": False}
            u = stated[c["task_id"]].get(cond, "NOT_VISIBLE")
            preds["R_STATED"] = False if u == "NOT_VISIBLE" else (None if ct is None or u is None else ct != u)
            for r, p in preds.items():
                agree[r] += p is not None and p == j["uflag"]
        sc["unit_decision_agreement"] = {r: frac(agree[r], n) for r in ("R_STRUCT_SQL", "R_STATED")} | {"best_constant": frac(max(agree["CONST_FLAG"], agree["CONST_ACCEPT"]), n)}
        out[cond] = sc
    return out


def score_bird(J):
    T = {t["task_id"]: t for t in json.loads((DATA / "bird_spider/tasks_34.json").read_text(encoding="utf-8"))["tasks"]}
    C = json.loads((DATA / "bird_spider/candidates_68.json").read_text(encoding="utf-8"))["candidates"]
    STR = {"S1": lambda t: t["stratum"] == "S1", "S1_clean": lambda t: t["stratum"] == "S1" and not t["gold_quality_notes"],
           "S2": lambda t: t["stratum"] == "S2_unpinned", "T1": lambda t: t["stratum"] == "T1_clear"}
    RULES = {"a_original_question_unit": lambda c: c["counted_table"] != T[c["task_id"]]["question_named_table"],
             "b_predicate_table": lambda c: None if T[c["task_id"]]["predicate_table"] is None else c["counted_table"] != T[c["task_id"]]["predicate_table"],
             "c_many_side_table": lambda c: c["counted_table"] != T[c["task_id"]]["n_side"]}
    out = {}
    for probe in ("stated", "neutralized", "cuefree_neutralized"):
        if not any(k[1] == probe for k in J):
            continue
        cell = lambda c: J.get((c["candidate_id"], probe), {"state": "MISSING", "flag": False, "uflag": False})
        sc = {"strata": {}, "rule_agreement": {}}
        for s, keep in STR.items():
            for role in ("cand_entity", "cand_many"):
                cs = [c for c in C if keep(T[c["task_id"]]) and c["role"] == role]
                par = [c for c in cs if cell(c)["state"] == "PARSED"]
                sc["strata"][f"{s}|{role}"] = {"unit_flags": frac(sum(cell(c)["uflag"] for c in par), len(par)), "any_flags": frac(sum(cell(c)["flag"] for c in par), len(par)),
                                               "intended": role == T[cs[0]["task_id"]]["intended"]}
        for r, f in RULES.items():
            cs = [c for c in C if f(c) is not None and cell(c)["state"] == "PARSED"]
            sc["rule_agreement"][r] = frac(sum(cell(c)["uflag"] == f(c) for c in cs), len(cs))
        out[probe] = sc
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description="Diagnostic scorecard for an LLM SQL verifier")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--panel"); g.add_argument("--bird")
    ap.add_argument("--out")
    a = ap.parse_args(argv)
    if a.panel:
        res = {v: score_panel(J) for v, J in read_judgments(a.panel, "condition_id").items()}
    else:
        res = {v: score_bird(J) for v, J in read_judgments(a.bird, "probe").items()}
    text = json.dumps(res, indent=1)
    if a.out:
        Path(a.out).write_text(text + "\n", encoding="utf-8")
    print(text if not a.out else f"scorecard written to {a.out} ({len(res)} verifier(s))")
    return 0


if __name__ == "__main__":
    sys.exit(main())
