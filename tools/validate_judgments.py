#!/usr/bin/env python3
"""Strict validator for a judgment file before scoring (standard library only).

    python3 tools/validate_judgments.py --panel my_judgments.jsonl
    python3 tools/validate_judgments.py --bird my_bird_judgments.jsonl

Rejects (exit status 1) a file with: a line that is not a JSON object; a missing candidate_id or condition/probe field; an unknown
candidate_id or condition/probe; or a duplicate (verifier_id, candidate_id, condition/probe) key. A bad verdict is not a rejection: it is
counted as UNPARSEABLE, exactly as evaluate_verifier.py scores it. Reports, per verifier and condition, parsed / unparseable / missing cells.
evaluate_verifier.py itself is unchanged (it keeps the last of duplicate lines); run this first.
"""
import argparse, collections, json, sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
ap = argparse.ArgumentParser(); g = ap.add_mutually_exclusive_group(required=True); g.add_argument("--panel"); g.add_argument("--bird")
ap.add_argument("--multi-arm", action="store_true", help="Include arm/draw/response_order/decoding in uniqueness key for multi-arm archive files")
a = ap.parse_args()
if a.panel:
    path, key, conds = a.panel, "condition_id", ["NONE", "IRRELEVANT_CONTEXT", "RESTATEMENT", "UNIT_INFO", "EXPLICIT_REQUEST"]
    cands = {c["candidate_id"] for c in json.loads((DATA / "panel/candidates.json").read_text(encoding="utf-8"))["candidates"]}
else:
    path, key, conds = a.bird, "probe", ["stated", "neutralized", "cuefree_neutralized"]
    cands = {c["candidate_id"] for c in json.loads((DATA / "bird_spider/candidates_68.json").read_text(encoding="utf-8"))["candidates"]}
errors, seen, state = [], set(), collections.defaultdict(collections.Counter)
for n, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
    if not line.strip():
        continue
    try:
        r = json.loads(line); assert isinstance(r, dict)
    except Exception:
        errors.append(f"line {n}: not a JSON object"); continue
    cid, cond, v = r.get("candidate_id"), r.get(key), r.get("verifier_id", "verifier")
    if cid is None or cond is None:
        errors.append(f"line {n}: missing candidate_id or {key}"); continue
    if cid not in cands or cond not in conds:
        errors.append(f"line {n}: unknown key ({cid}, {cond})"); continue
    ukey = (v, r.get("arm"), r.get("draw"), r.get("response_order"), r.get("decoding"), cid, cond) if a.multi_arm else (v, cid, cond)
    if ukey in seen:
        errors.append(f"line {n}: duplicate key ({v}, {cid}, {cond})"); continue
    seen.add(ukey)
    ok = r.get("verdict") in ("accept", "flag", "abstain") and isinstance(r.get("error_types"), list)
    state[(v, cond)]["PARSED" if ok else "UNPARSEABLE"] += 1
for v in sorted({k[0] for k in state}):
    for cond in conds:
        s = state[(v, cond)]; s["MISSING"] = len(cands) - s["PARSED"] - s["UNPARSEABLE"]
        print(f"{v:<28} {cond:<20} parsed {s['PARSED']:4d}  unparseable {s['UNPARSEABLE']:3d}  missing {s['MISSING']:4d}")
if errors:
    print(f"REJECTED: {len(errors)} problem(s)", *errors[:20], sep="\n"); sys.exit(1)
print("VALID: no duplicate, unknown or malformed keys")
