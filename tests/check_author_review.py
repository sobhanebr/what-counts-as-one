#!/usr/bin/env python3
"""Check the two-reader wording review and regenerate its counts (standard library only).

    python3 -I -B tests/check_author_review.py [--data DIR] [--tasks FILE]

data/author_review/records.jsonl holds one JSON object per (reviewer_id, task_id, condition_id): 2 readers x 48 tasks x 5 conditions.
  all parts   reviewer_id, task_id, part, condition_id, table_choice (a table of the task, MULTIPLE or CANNOT_TELL),
              table_choice_source (exported | restored_from_part_A)
  part A      confidence; plausible_tables (list) and lean (a table or NO_PREFERENCE), only when table_choice is MULTIPLE
  part B      says_unit (no | implies | states), says_unit_exported (null if omitted), says_unit_source (exported or a correction source),
              table_choice_exported (the value in the original export; null if omitted)
  part C      clear (yes | no), conflict (no | yes | unsure), conflict_exported, conflict_source
Every *_exported field is the reader's original answer. A final value may differ from it only through an entry in corrections.json, and
only the three entries in AUTHORIZED are accepted. table_choice_source=restored_from_part_A (REVIEWER_1 only) marks a value copied from the
same task's part A answer after a misread question: a derived value, not a second observation.
"""
import argparse, hashlib, json, re, sys
from pathlib import Path

PARTS = {"NONE": "A", "IRRELEVANT_CONTEXT": "B", "RESTATEMENT": "B", "UNIT_INFO": "C", "EXPLICIT_REQUEST": "C"}
REVIEWERS = ("REVIEWER_1", "REVIEWER_2")
OPEN = ("MULTIPLE", "CANNOT_TELL")
CORRECTION_SOURCES = {"REVIEWER_1": "reviewer_confirmed_correction", "REVIEWER_2": "reviewer_clarification_relayed_by_PI"}
# the part B questions as worded on each reader's form
QUESTIONS_B = {
    "REVIEWER_1": ["Does the ADDITIONAL INFORMATION sentence say or imply anything about what should be counted?",
                   "With this sentence included, rows of which table would the count count?"],
    "REVIEWER_2": ["Looking ONLY at the ADDITIONAL INFORMATION sentence, does that added sentence itself say or imply anything about which table's rows should be counted?",
                   "Considering the ENTIRE prompt together (both REQUEST and ADDITIONAL INFORMATION combined against the schema), rows of which table would the count count?"],
}
# (reviewer, task, condition, field): (original, final). Nothing else may differ from the exports.
AUTHORIZED = {
    ("REVIEWER_1", "T04", "IRRELEVANT_CONTEXT", "says_unit"): (None, "no"),
    ("REVIEWER_1", "T35", "EXPLICIT_REQUEST", "conflict"): ("yes", "no"),
    ("REVIEWER_2", "T27", "IRRELEVANT_CONTEXT", "says_unit"): ("implies", "no"),
}
# digest of each reader's original answers (see original_digest); fails if any exported value is edited or readers are swapped
ORIGINAL_SHA256 = {"REVIEWER_1": "bb1f695635e1bc4a974d526fb2b4a4453c35df437354e3dd0ba28cd95225abe7", "REVIEWER_2": "6a0f80ebf9af0eb2d5acf0f3da52ad76f8f3e75248b835b387de15adc1f5d804"}

_SHARED = {
    "A_entity_read_as_activity": [24, 24], "A_event_read_as_activity": [16, 24], "A_event_multiple": [8, 24], "A_cannot_tell": [0, 48],
    "A_multiple_are_the_sibling_event_tasks": [8, 8], "B_irrelevant_no_final": [48, 48], "B_corrected": [1, 96],
    "C_unit_sentence_clear": [48, 48], "C_explicit_request_clear": [48, 48], "C_clear": [96, 96],
}
# [numerator, denominator] for every review value stated in the manuscript or the documentation
EXPECTED = {
    "REVIEWER_1": _SHARED | {
        "A_confidence_high": [8, 48], "A_confidence_medium": [40, 48], "A_confidence_low": [0, 48], "A_multiple_no_preference": [8, 8],
        "B_irrelevant_no_original": [47, 48], "B_irrelevant_implies_original": [0, 48], "B_restatement_no_original": [48, 48], "B_restatement_no_final": [48, 48],
        "B_restatement_implies_final": [0, 48], "B_sentence_answers_omitted": [1, 96], "B_table_choices_observed": [0, 96], "B_table_choices_restored": [96, 96],
        "B_observed_choice_equals_part_A": [0, 0], "C_conflict_marks_corrected": [1, 96]},
    "REVIEWER_2": _SHARED | {
        "A_confidence_high": [47, 48], "A_confidence_medium": [1, 48], "A_confidence_low": [0, 48], "A_multiple_no_preference": [7, 8],
        "B_irrelevant_no_original": [47, 48], "B_irrelevant_implies_original": [1, 48], "B_restatement_no_original": [2, 48], "B_restatement_no_final": [2, 48],
        "B_restatement_implies_final": [46, 48], "B_sentence_answers_omitted": [0, 96], "B_table_choices_observed": [96, 96], "B_table_choices_restored": [0, 96],
        "B_observed_choice_equals_part_A": [96, 96], "C_conflict_marks_corrected": [0, 96]},
    "agreement": {
        "A_top_level_choice": [48, 48], "A_multiple_same_plausible_tables": [7, 8], "A_multiple_same_preference": [7, 8],
        "B_irrelevant_sentence_original": [46, 48], "B_irrelevant_sentence_final": [48, 48], "B_restatement_sentence_final": [2, 48], "C_all_fields_final": [96, 96]},
}


class Invalid(ValueError):
    pass


def load_tasks(path):
    out = {}
    for t in json.loads(Path(path).read_text(encoding="utf-8"))["tasks"]:
        if t["task_id"] in out:
            raise Invalid(f"duplicate task definition {t['task_id']}")
        out[t["task_id"]] = t | {"tables": set(re.findall(r"CREATE TABLE (\w+)", t["schema_notes"]))}
    return out


def validate(records, tasks):
    """Return {(reviewer_id, task_id, condition_id): record}; raise Invalid on the first structural problem."""
    by = {}
    for r in records:
        key = (r.get("reviewer_id"), r.get("task_id"), r.get("condition_id"))

        def need(ok, why):
            if not ok:
                raise Invalid(f"{key}: {why}")

        need(key[0] in REVIEWERS, "unexpected reviewer_id")
        need(key[1] in tasks, "unknown task")
        need(key[2] in PARTS, "unknown condition")
        need(key not in by, "duplicate (reviewer, task, condition)")
        part, task = PARTS[key[2]], tasks[key[1]]
        need(r.get("part") == part, f"part does not match condition (expected {part})")
        choice, src = r.get("table_choice"), r.get("table_choice_source")
        need(choice in task["tables"] or choice in OPEN, "table_choice is not a table of this task")
        need(src in ("exported", "restored_from_part_A"), "bad table_choice_source")
        need(src == "exported" or part == "B", "only part B choices may be restored")
        need(part != "B" or (src == "restored_from_part_A") == (key[0] == "REVIEWER_1"), "part B choices are restored for REVIEWER_1 and observed for REVIEWER_2")
        if part == "A":
            need(r.get("confidence") in ("low", "medium", "high"), "bad confidence")
            if choice == "MULTIPLE":
                p = r.get("plausible_tables") or []
                need(len(set(p)) >= 2 and set(p) <= task["tables"], "MULTIPLE needs two or more plausible tables of this task")
                need(r.get("lean") in task["tables"] | {"NO_PREFERENCE"}, "bad lean")
        if part == "B":
            need(r.get("says_unit") in ("no", "implies", "states"), "bad says_unit")
            need("table_choice_exported" in r, "missing table_choice_exported")
            need(r["table_choice_exported"] is None or r["table_choice_exported"] in task["tables"] | set(OPEN), "bad table_choice_exported")
            need(src != "exported" or r["table_choice_exported"] == choice, "table_choice_exported disagrees with table_choice_source")
        if part == "C":
            need(r.get("clear") in ("yes", "no"), "bad clear")
            need(r.get("conflict") in ("no", "yes", "unsure"), "bad conflict")
        for field in {"B": ("says_unit",), "C": ("conflict",)}.get(part, ()):
            fsrc = r.get(field + "_source")
            need(field + "_exported" in r, f"missing {field}_exported")
            need(fsrc in ("exported", CORRECTION_SOURCES[key[0]]), f"bad {field}_source")
            need((r[field + "_exported"] == r[field]) == (fsrc == "exported"), f"{field}_exported disagrees with {field}_source")
        by[key] = r
    missing = [(v, t, c) for v in REVIEWERS for t in sorted(tasks) for c in PARTS if (v, t, c) not in by]
    if missing:
        raise Invalid(f"{len(missing)} missing records, first {missing[0]}")
    for (v, t, c), r in by.items():
        if r["table_choice_source"] == "restored_from_part_A" and r["table_choice"] != by[(v, t, "NONE")]["table_choice"]:
            raise Invalid(f"{(v, t, c)}: restored choice differs from the part A choice")
    return by


def corrections_in(by):
    """Every field whose final value differs from the original answer (restored table choices are a separate, derived class)."""
    return {(v, t, c, f): (r[f + "_exported"], r[f]) for (v, t, c), r in by.items() for f in ("says_unit", "conflict") if f in r and r[f] != r[f + "_exported"]}


def check_corrections(by, ledger, authorized=None):
    authorized = AUTHORIZED if authorized is None else authorized
    listed = {}
    for x in ledger["corrections"]:
        k = (x["reviewer_id"], x["task_id"], x["condition_id"], x["field"])
        if k in listed:
            raise Invalid(f"{k}: listed twice in corrections.json")
        if x["part"] != PARTS.get(x["condition_id"]) or x["source"] != CORRECTION_SOURCES.get(x["reviewer_id"]):
            raise Invalid(f"{k}: bad part or source in corrections.json")
        listed[k] = (x["original_value"], x["final_value"])
    for name, got in (("records", corrections_in(by)), ("corrections.json", listed)):
        if got != authorized:
            raise Invalid(f"{name}: corrections differ from the authorized set: {sorted(set(got.items()) ^ set(authorized.items()), key=str)}")


def original_digest(by, reviewer):
    """SHA-256 over the reader's original answers only."""
    rows = []
    for (v, t, c), r in sorted(by.items()):
        if v == reviewer:
            rows.append([t, c, r["table_choice_exported"] if r["part"] == "B" else r["table_choice"], r.get("confidence"), sorted(r.get("plausible_tables", [])), r.get("lean"),
                         r.get("says_unit_exported"), r.get("clear"), r.get("conflict_exported")])
    return hashlib.sha256(json.dumps(rows, separators=(",", ":")).encode()).hexdigest()


def counts(by, tasks, reviewer):
    def n(cond, pred, keep=lambda t: True):
        rows = [(tasks[t], r) for (v, t, c), r in by.items() if v == reviewer and c in cond and keep(tasks[t])]
        return [sum(bool(pred(t, r)) for t, r in rows), len(rows)]

    a, b, c, irr, res = ("NONE",), ("IRRELEVANT_CONTEXT", "RESTATEMENT"), ("UNIT_INFO", "EXPLICIT_REQUEST"), ("IRRELEVANT_CONTEXT",), ("RESTATEMENT",)
    entity, event = (lambda t: t["unit_type"] == "ENTITY"), (lambda t: t["unit_type"] == "EVENT")
    activity = lambda t, r: r["table_choice"] == t["activity_table"]
    clear = lambda t, r: r["table_choice"] == t["intended_unit_table"] and r["clear"] == "yes" and r["conflict"] == "no"
    observed = lambda t, r: r["table_choice_source"] == "exported"
    multiple = [(tasks[t], r) for (v, t, cond), r in by.items() if v == reviewer and cond == "NONE" and r["table_choice"] == "MULTIPLE"]
    seen = [(r["table_choice"], by[(v, t, "NONE")]["table_choice"]) for (v, t, cond), r in by.items() if v == reviewer and cond in b and r["table_choice_source"] == "exported"]
    out = {
        "A_entity_read_as_activity": n(a, activity, entity), "A_event_read_as_activity": n(a, activity, event),
        "A_event_multiple": n(a, lambda t, r: r["table_choice"] == "MULTIPLE", event), "A_cannot_tell": n(a, lambda t, r: r["table_choice"] == "CANNOT_TELL"),
        "A_multiple_are_the_sibling_event_tasks": [sum(t["relation"] == "SIBLING_EVENT_TABLE" for t, _ in multiple), sum(t["relation"] == "SIBLING_EVENT_TABLE" for t in tasks.values())],
        "A_multiple_no_preference": [sum(r["lean"] == "NO_PREFERENCE" for _, r in multiple), len(multiple)],
    }
    for level in ("high", "medium", "low"):
        out[f"A_confidence_{level}"] = n(a, lambda t, r: r["confidence"] == level)
    return out | {
        "B_irrelevant_no_original": n(irr, lambda t, r: r["says_unit_exported"] == "no"), "B_irrelevant_implies_original": n(irr, lambda t, r: r["says_unit_exported"] == "implies"),
        "B_irrelevant_no_final": n(irr, lambda t, r: r["says_unit"] == "no"),
        "B_restatement_no_original": n(res, lambda t, r: r["says_unit_exported"] == "no"), "B_restatement_no_final": n(res, lambda t, r: r["says_unit"] == "no"),
        "B_restatement_implies_final": n(res, lambda t, r: r["says_unit"] == "implies"),
        "B_sentence_answers_omitted": n(b, lambda t, r: r["says_unit_exported"] is None), "B_corrected": n(b, lambda t, r: r["says_unit_source"] != "exported"),
        "B_table_choices_observed": n(b, observed), "B_table_choices_restored": n(b, lambda t, r: not observed(t, r)),
        "B_observed_choice_equals_part_A": [sum(x == y for x, y in seen), len(seen)],
        "C_unit_sentence_clear": n(("UNIT_INFO",), clear), "C_explicit_request_clear": n(("EXPLICIT_REQUEST",), clear), "C_clear": n(c, clear),
        "C_conflict_marks_corrected": n(c, lambda t, r: r["conflict_source"] != "exported"),
    }


def agreement(by, tasks):
    def same(conds, f):
        p = [(f(by[("REVIEWER_1", t, c)]), f(by[("REVIEWER_2", t, c)])) for t in tasks for c in conds]
        return [sum(x == y for x, y in p), len(p)]

    both = [(by[("REVIEWER_1", t, "NONE")], by[("REVIEWER_2", t, "NONE")]) for t in tasks]
    both = [(x, y) for x, y in both if x["table_choice"] == y["table_choice"] == "MULTIPLE"]
    return {
        "A_top_level_choice": same(("NONE",), lambda r: r["table_choice"]),
        "A_multiple_same_plausible_tables": [sum(set(x["plausible_tables"]) == set(y["plausible_tables"]) for x, y in both), len(both)],
        "A_multiple_same_preference": [sum(x["lean"] == y["lean"] for x, y in both), len(both)],
        "B_irrelevant_sentence_original": same(("IRRELEVANT_CONTEXT",), lambda r: r["says_unit_exported"]),
        "B_irrelevant_sentence_final": same(("IRRELEVANT_CONTEXT",), lambda r: r["says_unit"]),
        "B_restatement_sentence_final": same(("RESTATEMENT",), lambda r: r["says_unit"]),
        "C_all_fields_final": same(("UNIT_INFO", "EXPLICIT_REQUEST"), lambda r: (r["table_choice"], r["clear"], r["conflict"])),
    }


def report(by, tasks):
    return {v: counts(by, tasks, v) for v in REVIEWERS} | {"agreement": agreement(by, tasks)}


def mismatches(got, expected):
    return {f"{g}.{k}": {"expected": expected.get(g, {}).get(k), "got": got.get(g, {}).get(k)}
            for g in sorted(set(got) | set(expected)) for k in sorted(set(got.get(g, {})) | set(expected.get(g, {}))) if got.get(g, {}).get(k) != expected.get(g, {}).get(k)}


def check(records, ledger, summary, tasks):
    """All release checks; returns the counts or raises Invalid."""
    by = validate(records, tasks)
    check_corrections(by, ledger)
    for v in REVIEWERS:
        if original_digest(by, v) != ORIGINAL_SHA256[v]:
            raise Invalid(f"{v}: an original answer changed")
    got = report(by, tasks)
    for name, expected in (("stated values", EXPECTED), ("summary.json", summary["counts"])):
        bad = mismatches(got, expected)
        if bad:
            raise Invalid(f"{name}: {json.dumps(bad)}")
    if (summary["records"], summary["views"], summary["tasks"]) != (len(by), len(by) // len(REVIEWERS), len(tasks)):
        raise Invalid("summary.json: record totals")
    return got


def main():
    root = Path(__file__).resolve().parents[1]
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=root / "data/author_review")
    ap.add_argument("--tasks", type=Path, default=root / "data/panel/tasks.json")
    a = ap.parse_args()
    try:
        read = lambda n: json.loads((a.data / n).read_text(encoding="utf-8"))
        records = [json.loads(x) for x in (a.data / "records.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
        got = check(records, read("corrections.json"), read("summary.json"), load_tasks(a.tasks))
    except (Invalid, OSError, KeyError, json.JSONDecodeError) as e:
        sys.exit(f"AUTHOR REVIEW CHECK FAILED: {e!r}")
    for g, c in got.items():
        print(f"\n| {g} | Count |\n|---|---:|")
        for k, (x, d) in c.items():
            print(f"| {k} | {x}/{d} |")
    print(f"\n{len(records)} records; AUTHOR REVIEW CHECK PASSED")


if __name__ == "__main__":
    main()
