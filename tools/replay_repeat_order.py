#!/usr/bin/env python3
"""Recompute the paper's repeat and response-order diagnostics from release files.

Usage: python -X utf8 replay_repeat_order.py /path/to/resource_release

The diagnostic is descriptive: each recorded draw is scored separately. A cell
without a parseable verdict is excluded from its own metric and from a paired
comparison with another draw. An abstention is a parsed non-flag, in accordance
with the released scorecard. No judgments are relabeled or imputed.
"""

import argparse
import collections
import hashlib
import itertools
import json
from pathlib import Path


CONDITIONS = ("IRRELEVANT_CONTEXT", "UNIT_INFO")
VERDICTS = {"accept", "flag", "abstain"}


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def parsed(row):
    return row["verdict"] in VERDICTS and isinstance(row["error_types"], list)


def flag(row):
    return row["verdict"] == "flag"


def unit_flag(row):
    return flag(row) and "unit" in row["error_types"]


def unit_error(candidate):
    return candidate["label_group"] in ("pure_unit_error", "combined_error")


def control(candidate):
    return candidate["label_group"] == "correct_control"


def mismatch(candidate):
    return candidate["extracted"]["counted_table"] != candidate["extracted"]["activity_sql"]


def fraction(rows, candidates, subset, predicate):
    chosen = [row for row in rows.values() if parsed(row) and subset(candidates[row["candidate_id"]])]
    return f"{sum(predicate(row) for row in chosen)}/{len(chosen)}"


def count_condition(group, condition, candidates):
    relevant = {key: row for key, row in group.items() if key[1] == condition}
    unit_hits = fraction(relevant, candidates, unit_error, unit_flag)
    control_flags = fraction(relevant, candidates, control, flag)
    default_hits = fraction(relevant, candidates, lambda c: c["default_conforming_entity_error"], unit_flag)
    eligible = [row for row in relevant.values() if parsed(row)]
    agreement = sum(unit_flag(row) == mismatch(candidates[row["candidate_id"]]) for row in eligible)
    abstain = sum(row["verdict"] == "abstain" for row in eligible)
    return unit_hits, control_flags, default_hits, f"{agreement}/{len(eligible)}", abstain, len(relevant) - len(eligible)


def cell_flips(a, b):
    assert a.keys() == b.keys(), "paired draws differ in requested cells"
    comparable = [key for key in a if parsed(a[key]) and parsed(b[key])]
    return f"{sum(unit_flag(a[key]) != unit_flag(b[key]) for key in comparable)}/{len(comparable)}"


def replay_gate(group, candidates):
    candidate_ids = {key[0] for key in group}
    taken = {}
    for candidate_id in sorted(candidate_ids):
        condition = "UNIT_INFO" if mismatch(candidates[candidate_id]) else "IRRELEVANT_CONTEXT"
        taken[candidate_id, condition] = group[candidate_id, condition]
    return fraction(taken, candidates, unit_error, unit_flag), fraction(taken, candidates, control, flag)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resource_root", type=Path)
    args = parser.parse_args()
    root = args.resource_root
    panel = root / "data/panel"
    bird = root / "data/bird_spider"
    candidates = {c["candidate_id"]: c for c in json.loads((panel / "candidates.json").read_text(encoding="utf-8"))["candidates"]}
    assert len(candidates) == 528
    assert all(c["extracted"]["counted_table"] is not None and c["extracted"]["activity_sql"] is not None for c in candidates.values())

    primary = read_jsonl(panel / "judgments.jsonl") + read_jsonl(panel / "judgments_v4_v5.jsonl")
    repeats = read_jsonl(panel / "judgments_repeat_and_order.jsonl")
    external_repeats = read_jsonl(bird / "judgments_repeat.jsonl")
    groups = collections.defaultdict(dict)
    for row in repeats:
        key = (row["verifier_id"], row["response_order"], row["draw"])
        cell = (row["candidate_id"], row["condition_id"])
        assert cell not in groups[key]
        groups[key][cell] = row

    for row in primary:
        verifier = row["verifier_id"]
        key = (verifier, "verdict_first", 0)
        cell = (row["candidate_id"], row["condition_id"])
        if cell in groups[verifier, "verdict_first", 1]:
            assert cell not in groups[key]
            groups[key][cell] = row

    print("# Repeat and response-order replay from saved judgments\n")
    print("The two extra verdict-first draws cover the 12-task slice for GPT-OSS, Gemma and Nemotron and the 48-task primary contrast for Qwen and Llama. The two rationale-first draws cover all 48 tasks for Qwen and Llama. Draw 0 is the original experiment, restricted to the same sampled tasks for comparability.\n")
    print("The replay uses the released candidate labels and unit-tag readings (flag with `unit` in `error_types`), not an independent semantic gold standard. Abstentions are parsed non-flags; missing or unparseable cells are excluded from denominators and never imputed. Mismatch-gate policy outcomes use each draw's own two conditions and the released counted/date-table mismatch.\n")
    print("| Verifier | Order | Draw | Conditions | Unit-tagged hits | Control flags | Default hits | Structural agreement | Abstain | Unparsed |\n|---|---|---:|---|---:|---:|---:|---:|---:|---:|")
    for (verifier, order, draw), group in sorted(groups.items()):
        assert group.keys() == groups[verifier, "verdict_first", 1].keys()
        for condition in CONDITIONS:
            line = [verifier, order, str(draw), condition, *map(str, count_condition(group, condition, candidates))]
            print("| " + " | ".join(line) + " |")

    print("\n## Unit-tag flips among jointly parsed cells\n")
    print("| Verifier | Within verdict-first (0~1, 0~2, 1~2) | Within rationale-first (1~2) | Between orders (rationale1~verdict0,1,2; rationale2~verdict0,1,2) |\n|---|---|---|---|")
    for verifier in sorted({key[0] for key in groups}):
        v = [groups[verifier, "verdict_first", draw] for draw in range(3)]
        r = [groups[verifier, "rationale_first", draw] for draw in (1, 2)] if (verifier, "rationale_first", 1) in groups else []
        within = ", ".join(cell_flips(a, b) for a, b in itertools.combinations(v, 2))
        rationale = cell_flips(*r) if r else "–"
        between = ", ".join(cell_flips(a, b) for a, b in itertools.product(r, v)) if r else "–"
        print(f"| {verifier} | {within} | {rationale} | {between} |")

    print("\n## Mismatch-gated clarification (Qwen and Llama, archived decisions)\n")
    print("| Verifier | Order | Draw | Unit hits | Control flags |\n|---|---|---:|---:|---:|")
    for (verifier, order, draw), group in sorted(groups.items()):
        if (verifier, "rationale_first", 1) in groups:
            hit, alarms = replay_gate(group, candidates)
            print(f"| {verifier} | {order} | {draw} | {hit} | {alarms} |")

    print("\n## Repeat and response-order inventory\n")
    for name, rows in (("Panel repeat/order", repeats), ("External repeats", external_repeats)):
        print(f"- {name}: {len(rows):,} records, {sum(parsed(row) for row in rows):,} parsed verdicts, {sum(row['verdict'] == 'abstain' for row in rows):,} abstentions.")

    print("\n## Input SHA-256\n")
    for path in (panel / "candidates.json", panel / "judgments.jsonl", panel / "judgments_v4_v5.jsonl", panel / "judgments_repeat_and_order.jsonl", bird / "judgments_repeat.jsonl"):
        print(f"- `{path.relative_to(root).as_posix()}` `{hashlib.sha256(path.read_bytes()).hexdigest()}`")


if __name__ == "__main__":
    main()
