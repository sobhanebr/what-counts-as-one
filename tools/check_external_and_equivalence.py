"""Recompute external-probe summaries using only the released JSON files.

Usage: python check_external_and_equivalence.py RESOURCE_DIRECTORY
No inference, benchmark database access, or writes.
"""

import collections
import hashlib
import json
import sys
from pathlib import Path


root = Path(sys.argv[1])
paths = (
    "data/bird_spider/tasks_34.json",
    "data/bird_spider/candidates_68.json",
    "data/bird_spider/judgments.jsonl",
    "data/bird_spider/judgments_v4_v5.jsonl",
    "data/catalog/grain_orthogonal_cases_65.jsonl",
    "data/equivalence_screen/judgments.jsonl",
    "data/equivalence_screen/pairs.json",
)


def read_json(path):
    return json.loads((root / path).read_text(encoding="utf-8"))


def read_jsonl(path):
    return [json.loads(line) for line in (root / path).read_text(encoding="utf-8").splitlines() if line]


tasks = read_json(paths[0])["tasks"]
candidates = read_json(paths[1])["candidates"]
rows = read_jsonl(paths[2]) + read_jsonl(paths[3])
indexed = {(row["verifier_id"], row["probe"], row["candidate_id"]): row for row in rows}
models = sorted({row["verifier_id"] for row in rows})
assert len(tasks) == 34 and len(candidates) == 68
assert len(indexed) == len(rows) == 680
assert all(row["verdict"] in ("accept", "flag", "abstain") for row in rows)

s1 = {task["task_id"] for task in tasks if task["stratum"] == "S1"}
unchanged_evidence = {
    task["task_id"] for task in tasks
    if task["task_id"] in s1 and task["evidence_stated"] == task["evidence_neutralized"]
}
assert len(s1) == 22 and len(unchanged_evidence) == 10


def unit_tag(verdict):
    return verdict["verdict"] == "flag" and "unit" in verdict["error_types"]


def counts(model, selected):
    results = {}
    for probe in ("neutralized", "stated"):
        verdicts = [indexed[model, probe, candidate["candidate_id"]] for candidate in selected]
        results[probe] = {
            "flags": sum(row["verdict"] == "flag" for row in verdicts),
            "unit_flags": sum(unit_tag(row) for row in verdicts),
            "abstentions": sum(row["verdict"] == "abstain" for row in verdicts),
        }
    return results


def direction(model, task_ids):
    changed = []
    for candidate in candidates:
        if candidate["task_id"] in task_ids:
            n = unit_tag(indexed[model, "neutralized", candidate["candidate_id"]])
            s = unit_tag(indexed[model, "stated", candidate["candidate_id"]])
            if n != s:
                changed.append(s == (candidate["role"] == "cand_many"))
    return {"toward_stated_unit": sum(changed), "changed": len(changed)}


ref = [candidate for candidate in candidates if candidate["task_id"] in s1 and candidate["role"] == "cand_entity"]
alt = [candidate for candidate in candidates if candidate["task_id"] in s1 and candidate["role"] == "cand_many"]
print(json.dumps({
    "file_sha256": {path: hashlib.sha256((root / path).read_bytes()).hexdigest() for path in paths},
    "evidence_unchanged_s1": sorted(unchanged_evidence),
    "evidence_edited_all": sum(task["evidence_stated"] != task["evidence_neutralized"] for task in tasks),
    "external": {
        model: {
            "s1_reference": counts(model, ref),
            "s1_alternative": counts(model, alt),
            "all_candidates": counts(model, candidates),
            "direction_all_s1": direction(model, s1),
            "direction_s1_unchanged_evidence": direction(model, unchanged_evidence),
            "direction_s1_edited_evidence": direction(model, s1 - unchanged_evidence),
        } for model in models
    },
    "orthogonal_strata": dict(collections.Counter(row["stratum"] for row in read_jsonl(paths[4]))),
    "equivalence": {
        "verdicts": dict(collections.Counter(row["verdict"] for row in read_jsonl(paths[5]))),
        "unique_item_ids": len({row["item_id"] for row in read_jsonl(paths[5])}),
        "non_acceptances": [row for row in read_jsonl(paths[5]) if row["verdict"] != "accept"],
        "signal_counts": read_json(paths[6])["signal_counts"],
    },
}, indent=2, ensure_ascii=False))
