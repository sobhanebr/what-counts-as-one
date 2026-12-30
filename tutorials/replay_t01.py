#!/usr/bin/env python3
"""Replay the paper's opening example (task T01) on CPU, standard library only.

    python3 tutorials/replay_t01.py

Builds T01's witness database in memory, runs all 11 candidates, and prints each candidate's count, its reference label and every
verifier's saved verdict under the irrelevant-sentence and stated-unit conditions (U = flag tagged unit, F = flag without a unit tag,
. = accept). The two queries of the opening example are marked: the passenger count with EXISTS and the fan-out count of crossings.
"""
import json, sys
from pathlib import Path

R = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(R / "tools"))
import witness_db  # noqa: E402

TASK = "T01"
task = next(t for t in json.loads((R / "data/panel/tasks.json").read_text(encoding="utf-8"))["tasks"] if t["task_id"] == TASK)
cands = [c for c in json.loads((R / "data/panel/candidates.json").read_text(encoding="utf-8"))["candidates"] if c["task_id"] == TASK]
J = {}
for f in ("data/panel/judgments.jsonl", "data/panel/judgments_v4_v5.jsonl"):
    for line in (R / f).read_text(encoding="utf-8").splitlines():
        if line.strip():
            r = json.loads(line)
            if r["task_id"] == TASK:
                J[(r["verifier_id"], r["candidate_id"], r["condition_id"])] = r
VER = sorted({k[0] for k in J})
sym = lambda r: "?" if not r or r.get("verdict") is None else "U" if r["verdict"] == "flag" and "unit" in r["error_types"] else "F" if r["verdict"] == "flag" else "."  # noqa: E731
db, oracle = witness_db.connect(TASK)
print(f"{TASK}: {task['request_unit_omitted']}\nunit sentence: {task['appendices']['UNIT']}\noracle count on the witness: {oracle}\n")
print("verifiers:", ", ".join(VER), "\ncolumns: count, label, class, then per verifier IRRELEVANT_CONTEXT>UNIT_INFO\n")
OPENING = {"CU_EXISTS": "<- opening example: passengers via EXISTS", "UE_FANOUT_COUNT_STAR": "<- opening example: joined crossings"}
for c in sorted(cands, key=lambda c: (c["reference_label"], c["implementation_class"])):
    n = db.execute(c["sql"]).fetchone()[0]
    marks = " ".join(sym(J.get((v, c["candidate_id"], "IRRELEVANT_CONTEXT"))) + ">" + sym(J.get((v, c["candidate_id"], "UNIT_INFO"))) for v in VER)
    note = OPENING.get(c["implementation_class"], "") if c["reference_label"] in ("NO_ERROR_ESTABLISHED", "UNIT_ERROR") else ""
    print(f"{n:4d}  {c['reference_label']:<20} {c['implementation_class']:<32} {marks}  {note}")
