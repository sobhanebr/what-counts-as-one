#!/usr/bin/env python3
"""Replay irrelevant-context rule selection using only the released panel."""

import argparse
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True

RULES = (
    "R_STRUCT_SQL",
    "R_STRUCT_REQ",
    "R_STATED_UNIT",
    "R_LEX_DISTINCT",
    "CONST_FLAG",
    "CONST_ACCEPT",
)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_judgments(path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            if line.strip():
                yield json.loads(line)


def choices(extraction, request_table):
    counted = extraction["counted_table"]
    date_table = extraction["activity_sql"]
    return {
        "R_STRUCT_SQL": None if counted is None or date_table is None else counted != date_table,
        "R_STRUCT_REQ": None if counted is None or request_table is None else counted != request_table,
        "R_STATED_UNIT": False,  # This condition has no stated unit.
        "R_LEX_DISTINCT": extraction["outer_form"] == "COUNT_DISTINCT",
        "CONST_FLAG": True,
        "CONST_ACCEPT": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resource_root", type=Path, help="release root containing tools/ and data/")
    args = parser.parse_args()
    root = args.resource_root.resolve()
    sys.path.insert(0, str(root / "tools"))
    import grain_extractor_core as core

    data = root / "data" / "panel"
    tasks = {t["task_id"]: t for t in read_json(data / "tasks.json")["tasks"]}
    candidates = {c["candidate_id"]: c for c in read_json(data / "candidates.json")["candidates"]}
    schemas = {tid: core.parse_schema(t["schema_notes"]) for tid, t in tasks.items()}
    request_tables = {
        tid: core.activity_from_request(task["request_unit_omitted"], schemas[tid])[0]
        for tid, task in tasks.items()
    }
    predictions = {}
    domains = {}
    for cid, candidate in candidates.items():
        tid = candidate["task_id"]
        extraction = core.analyse(candidate["sql"], schemas[tid])
        predictions[cid] = choices(extraction, request_tables[tid])
        domains[cid] = tasks[tid]["domain"]

    by_model = {}
    for filename in ("judgments.jsonl", "judgments_v4_v5.jsonl"):
        for row in read_judgments(data / filename):
            if row["condition_id"] != "IRRELEVANT_CONTEXT":
                continue
            model = by_model.setdefault(row["verifier_id"], {})
            cid = row["candidate_id"]
            if cid in model or cid not in candidates:
                raise ValueError(f"Duplicate or unknown candidate for {row['verifier_id']}: {cid}")
            if row["verdict"] not in ("flag", "accept", "abstain") or not isinstance(row["error_types"], list):
                raise ValueError(f"Unparsed irrelevant-context decision: {cid}")
            model[cid] = row["verdict"] == "flag" and "unit" in row["error_types"]

    all_domains = sorted(set(domains.values()))
    if len(candidates) != 528 or len(all_domains) != 4 or len(by_model) != 5:
        raise ValueError("Unexpected panel shape")
    print("verifier\theld-out domain\tselected rule\tagreement")
    for verifier, decisions in sorted(by_model.items()):
        if decisions.keys() != candidates.keys():
            raise ValueError(f"Incomplete irrelevant-context panel for {verifier}")
        total = 0
        for domain in all_domains:
            train = [cid for cid in decisions if domains[cid] != domain]
            test = [cid for cid in decisions if domains[cid] == domain]
            if len(train) != 396 or len(test) != 132:
                raise ValueError(f"Unexpected fold size for {verifier} / {domain}")

            def agree(cids, rule):
                return sum(predictions[cid][rule] == decisions[cid] for cid in cids)

            # max returns the earliest rule when training scores tie.
            selected = max(RULES, key=lambda rule: agree(train, rule))
            score = agree(test, selected)
            total += score
            print(f"{verifier}\t{domain}\t{selected}\t{score}/{len(test)}")
        print(f"{verifier}\tTOTAL\t\t{total}/{len(decisions)}")


if __name__ == "__main__":
    main()
