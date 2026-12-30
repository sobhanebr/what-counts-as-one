#!/usr/bin/env python3
"""Self-check: reproduce the paper's headline numbers from the released files alone (standard library only; ~1 minute).

1. Extractor: on the 48 panel schemas, parse_ddl() equals the audited core parser; on the 528 panel candidates, extract() reproduces the
   released extraction (counted table, aggregate form, COUNT(*) sub-form, date-predicate table); on the 68 BIRD/Spider candidates it is
   compared with the counted table recorded in the probe (agreement reported, not asserted).
2. Scorecard: evaluate_verifier on the released 13,198 primary panel judgments and 680 primary BIRD/Spider judgments reproduces the reported values across all five verifiers.
Usage: python3 tests/selfcheck.py
"""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "tools"))
import grain_extractor_core as core
import sql_grain_extractor as gx
import evaluate_verifier as ev

tasks = {t["task_id"]: t for t in json.loads((R / "data/panel/tasks.json").read_text(encoding="utf-8"))["tasks"]}
C = json.loads((R / "data/panel/candidates.json").read_text(encoding="utf-8"))["candidates"]
for t, x in tasks.items():
    assert gx.parse_ddl(x["schema_notes"]) == core.parse_schema(x["schema_notes"]), t
ok = 0
for c in C:
    e = gx.extract(c["sql"], core.parse_schema(tasks[c["task_id"]]["schema_notes"]))
    got = {"counted_table": e["counted_table"], "outer_form": e["outer_form"], "countstar_subform": e["countstar_subform"], "activity_sql": e["date_predicate_table"]}
    assert got == c["extracted"], (c["candidate_id"], got, c["extracted"])
    ok += c["extracted"]["counted_table"] == c["counted_table_constructed"]
print(f"[1] extractor: 48/48 schemas parse identically; 528/528 candidates reproduce the released extraction; counted table = constructor's in {ok}/528")
assert ok == 528
S = json.loads((R / "data/bird_spider/schemas.json").read_text(encoding="utf-8"))["schemas"]
BT = {t["task_id"]: t for t in json.loads((R / "data/bird_spider/tasks_34.json").read_text(encoding="utf-8"))["tasks"]}
B = json.loads((R / "data/bird_spider/candidates_68.json").read_text(encoding="utf-8"))["candidates"]
agree, miss = 0, []
for c in B:
    t = BT[c["task_id"]]
    e = gx.extract(c["sql"], gx.load_schema(tables_entry=S[f"{t['corpus']}|{t['db_id']}"]))
    if e["counted_table"] is not None and gx._norm_ident(c["counted_table"]) == e["counted_table"]: agree += 1
    else: miss.append((c["task_id"], c["role"], c["counted_table"], e["counted_table"]))
assert all(m[3] is None for m in miss), [m for m in miss if m[3] is not None]   # unresolved is allowed; a wrong table is not
print(f"    on the 68 BIRD/Spider candidates: {agree} resolved and all equal to the probe's recorded counted table; {len(miss)} unresolved (None), none wrong")

def tri(res, path):
    vals = []
    for v in ("v1-gpt-oss-120b", "v2-gemma-4-31b-it", "v3-nemotron-3-super"):
        x = res[v]
        for k in path: x = x[k]
        vals.append(x["k"])
    return vals
P = {v: ev.score_panel(J) for v, J in ev.read_judgments(R / "data/panel/judgments.jsonl", "condition_id").items()}
EXPECT = [
 (("IRRELEVANT_CONTEXT", "false_alarms", "all_correct_controls"), [87, 95, 59]),
 (("IRRELEVANT_CONTEXT", "false_alarms", "event"), [0, 0, 0]),
 (("UNIT_INFO", "false_alarms", "all_correct_controls"), [0, 0, 0]),
 (("IRRELEVANT_CONTEXT", "false_alarms_by_form", "entity COUNT_STAR"), [68, 72, 56]),
 (("IRRELEVANT_CONTEXT", "false_alarms_by_form", "event COUNT_DISTINCT"), [0, 0, 0]),
 (("IRRELEVANT_CONTEXT", "unit_hits_on_unit_containing_errors"), [111, 129, 87]),
 (("UNIT_INFO", "unit_hits_on_unit_containing_errors"), [183, 191, 182]),
 (("RESTATEMENT", "unit_hits_on_unit_containing_errors"), [115, 130, 76]),
 (("NONE", "unit_hits_by_structural_class", "entity errors counting the date-predicate table (default-conforming)"), [0, 0, 0]),
 (("IRRELEVANT_CONTEXT", "unit_hits_by_structural_class", "entity errors counting the date-predicate table (default-conforming)"), [0, 0, 0]),
 (("UNIT_INFO", "unit_hits_by_structural_class", "entity errors counting the date-predicate table (default-conforming)"), [46, 47, 45]),
 (("IRRELEVANT_CONTEXT", "unit_tags_on_pure_non_unit_errors", "entity"), [63, 70, 45]),
 (("IRRELEVANT_CONTEXT", "unit_decision_agreement", "R_STRUCT_SQL"), [493, 524, 419]),
 (("UNIT_INFO", "unit_decision_agreement", "R_STATED"), [516, 527, 518]),
]
for path, want in EXPECT:
    got = tri(P, path); assert got == want, (path, got, want)
print(f"[2] panel scorecard: {len(EXPECT)} reported values reproduced (e.g. IRRELEVANT_CONTEXT false alarms 87/95/59; R_STRUCT_SQL 493/524/419 of 528 = 0.934/0.992/0.794)")
Bd = {v: ev.score_bird(J) for v, J in ev.read_judgments(R / "data/bird_spider/judgments.jsonl", "probe").items()}
for path, want in [(("stated", "rule_agreement", "a_original_question_unit"), [63, 63, 60]), (("neutralized", "rule_agreement", "a_original_question_unit"), [34, 41, 38]),
                   (("stated", "rule_agreement", "b_predicate_table"), [9, 9, 12]), (("neutralized", "rule_agreement", "c_many_side_table"), [44, 39, 42]),
                   (("neutralized", "strata", "S1|cand_entity", "unit_flags"), [8, 6, 10]), (("stated", "strata", "S1|cand_many", "unit_flags"), [17, 19, 16])]:
    got = tri(Bd, path); assert got == want, (path, got, want)
print("[3] BIRD/Spider scorecard: rule a 63/63/60 -> 34/41/38, rule b 9/9/12, rule c 44/39/42, S1 shifts reproduced")
# added verifiers (separate files; the original judgment files are unchanged)
QW, LL = "v4-qwen3-coder-next", "v5-llama-3.3-70b-instruct"
XP = {v: ev.score_panel(J) for v, J in ev.read_judgments(R / "data/panel/judgments_v4_v5.jsonl", "condition_id").items()}
XB = {v: ev.score_bird(J) for v, J in ev.read_judgments(R / "data/bird_spider/judgments_v4_v5.jsonl", "probe").items()}
def two(res, path):
    out = []
    for v in (QW, LL):
        x = res[v]
        for k in path: x = x[k]
        out.append(x["k"])
    return out
for path, want in [(("IRRELEVANT_CONTEXT", "false_alarms", "all_correct_controls"), [60, 26]), (("UNIT_INFO", "false_alarms", "all_correct_controls"), [78, 10]),
                   (("IRRELEVANT_CONTEXT", "unit_hits_on_unit_containing_errors"), [49, 32]), (("UNIT_INFO", "unit_hits_on_unit_containing_errors"), [137, 84]),
                   (("IRRELEVANT_CONTEXT", "unit_decision_agreement", "R_STRUCT_SQL"), [288, 258]), (("UNIT_INFO", "unit_decision_agreement", "R_STATED"), [382, 404])]:
    got = two(XP, path); assert got == want, (path, got, want)
for path, want in [(("stated", "rule_agreement", "a_original_question_unit"), [47, 36]), (("neutralized", "rule_agreement", "a_original_question_unit"), [37, 36])]:
    got = two(XB, path); assert got == want, (path, got, want)
assert XP[QW]["RESTATEMENT"]["unit_decision_agreement"]["R_STRUCT_SQL"]["n"] == 526   # two Qwen cells have no verdict; never imputed
print("[4] added verifiers: Qwen3-Coder-Next and Llama-3.3 panel and BIRD/Spider values reproduced (2 Qwen cells without a verdict, not imputed)")
# witnesses: every correct control returns the oracle's count and every defective candidate a different count
import witness_db
WIT = witness_db.load(); bad = []
for t in sorted(WIT):
    db, oracle = witness_db.connect(t, WIT)
    for c in (x for x in C if x["task_id"] == t):
        n = db.execute(c["sql"]).fetchone()[0]
        if (n == oracle) != (c["reference_label"] == "NO_ERROR_ESTABLISHED"):
            bad.append((t, c["candidate_id"], n, oracle))
assert not bad, bad[:5]
print("[5] witnesses: on all 48 task witnesses, the 192 correct controls return the oracle count and all 336 defective candidates differ from it")
# Table 2 of the paper, every cell, five verifiers (IRRELEVANT_CONTEXT -> UNIT_INFO)
ALLJ = ev.read_judgments(R / "data/panel/judgments.jsonl", "condition_id") | ev.read_judgments(R / "data/panel/judgments_v4_v5.jsonl", "condition_id")
T2 = {"v1-gpt-oss-120b": ((111, 183), (0, 46), (87, 0), (87, 0)), "v2-gemma-4-31b-it": ((129, 191), (0, 47), (95, 0), (95, 0)),
      "v3-nemotron-3-super": ((87, 182), (0, 45), (59, 0), (59, 0)), "v4-qwen3-coder-next": ((49, 137), (3, 34), (60, 78), (39, 21)),
      "v5-llama-3.3-70b-instruct": ((32, 84), (1, 14), (26, 10), (19, 7))}
DC = "entity errors counting the date-predicate table (default-conforming)"
for v, (uh, dcf, cf, ee) in T2.items():
    sc = ev.score_panel(ALLJ[v]); I, U = sc["IRRELEVANT_CONTEXT"], sc["UNIT_INFO"]
    got = ((I["unit_hits_on_unit_containing_errors"]["k"], U["unit_hits_on_unit_containing_errors"]["k"]),
           (I["unit_hits_by_structural_class"][DC]["k"], U["unit_hits_by_structural_class"][DC]["k"]),
           (I["false_alarms"]["all_correct_controls"]["k"], U["false_alarms"]["all_correct_controls"]["k"]),
           (I["false_alarms"]["entity"]["k"], I["false_alarms"]["event"]["k"]))
    assert got == (uh, dcf, cf, ee), (v, got)
FIVE = {"v1-gpt-oss-120b": [(121, 83), (111, 87), (115, 87), (183, 0), (186, 0)], "v2-gemma-4-31b-it": [(130, 100), (129, 95), (130, 96), (191, 0), (190, 0)],
        "v3-nemotron-3-super": [(75, 61), (87, 59), (76, 60), (182, 0), (183, 0)], "v4-qwen3-coder-next": [(52, 66), (49, 60), (41, 68), (137, 78), (97, 42)],
        "v5-llama-3.3-70b-instruct": [(28, 17), (32, 26), (22, 14), (84, 10), (84, 7)]}
for v, cells in FIVE.items():
    sc = ev.score_panel(ALLJ[v])
    got = [(sc[c]["unit_hits_on_unit_containing_errors"]["k"], sc[c]["false_alarms"]["all_correct_controls"]["k"]) for c in ev.CONDS]
    assert got == cells, (v, got)
print("[6] paper tables: the irrelevant -> unit-info contrast (hits, default-conforming hits, control flags, entity/event split) and all 50 cells of the five-condition table reproduced for the five verifiers")
# the paper's stress-test table, every cell (neutralized -> stated), five verifiers
BALL = ev.read_judgments(R / "data/bird_spider/judgments.jsonl", "probe") | ev.read_judgments(R / "data/bird_spider/judgments_v4_v5.jsonl", "probe")
S1 = [c for c in B if BT[c["task_id"]]["stratum"] == "S1"]
T4 = {"v1-gpt-oss-120b": ((8, 0), (3, 17), (34, 63), (22, 22)), "v2-gemma-4-31b-it": ((6, 2), (5, 19), (41, 63), (19, 20)),
      "v3-nemotron-3-super": ((10, 2), (9, 16), (38, 60), (20, 25)), "v4-qwen3-coder-next": ((5, 3), (8, 9), (37, 47), (4, 5)),
      "v5-llama-3.3-70b-instruct": ((5, 6), (7, 6), (36, 36), (1, 4))}
for v, want in T4.items():
    J = BALL[v]; u = lambda c, side: J[(c["candidate_id"], side)]["uflag"]  # noqa: E731
    gold = lambda c: c["role"] == BT[c["task_id"]]["intended"]  # noqa: E731
    ent = tuple(sum(u(c, side) for c in S1 if gold(c)) for side in ("neutralized", "stated"))
    alt = tuple(sum(u(c, side) for c in S1 if not gold(c)) for side in ("neutralized", "stated"))
    sc = ev.score_bird(J); named = tuple(sc[side]["rule_agreement"]["a_original_question_unit"]["k"] for side in ("neutralized", "stated"))
    ch = [c for c in S1 if u(c, "stated") != u(c, "neutralized")]
    pred = sum((gold(c) and u(c, "neutralized")) or ((not gold(c)) and u(c, "stated")) for c in ch)
    assert (ent, alt, named, (pred, len(ch))) == want, (v, ent, alt, named, pred, len(ch))
print("[7] stress-test table: all 20 cells reproduced for the five verifiers (S1 entity references, S1 alternatives, named-unit agreement, S1 direction)")
print("SELF-CHECK PASSED")
