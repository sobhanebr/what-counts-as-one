#!/usr/bin/env python3
"""Replay all clean-prompt, greedy, bird_rf_clean, 5-model equivalence, and S1 audit checks on CPU."""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path


def main() -> None:
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1]
    cands = {c["candidate_id"]: c for c in json.loads((root / "data/panel/candidates.json").read_text(encoding="utf-8"))["candidates"]}

    def score_panel_subset(rows: list[dict], label: str) -> None:
        print(f"== {label} (n={len(rows)}) ==")
        for vid in sorted({r["verifier_id"] for r in rows}):
            for arm in sorted({r.get("arm", label) for r in rows if r["verifier_id"] == vid}):
                all_sub = [r for r in rows if r["verifier_id"] == vid and r.get("arm", label) == arm]
                sub = [r for r in all_sub if r.get("verdict") in ("accept", "flag", "abstain")]
                unp = len(all_sub) - len(sub)
                abst = sum(1 for r in sub if r["verdict"] == "abstain")
                jmap = {(r["candidate_id"], r["condition_id"]): r for r in sub}
                for cond in ("IRRELEVANT_CONTEXT", "UNIT_INFO"):
                    cs = [r for r in sub if r["condition_id"] == cond]
                    uh = sum(1 for r in cs if cands[r["candidate_id"]]["label_group"] in ("pure_unit_error", "combined_error") and r["verdict"] == "flag" and "unit" in r["error_types"])
                    u_den = sum(1 for r in cs if cands[r["candidate_id"]]["label_group"] in ("pure_unit_error", "combined_error"))
                    cf = sum(1 for r in cs if cands[r["candidate_id"]]["label_group"] == "correct_control" and r["verdict"] == "flag")
                    c_den = sum(1 for r in cs if cands[r["candidate_id"]]["label_group"] == "correct_control")
                    dc = sum(1 for r in cs if cands[r["candidate_id"]]["default_conforming_entity_error"] and r["verdict"] == "flag" and "unit" in r["error_types"])
                    d_den = sum(1 for r in cs if cands[r["candidate_id"]]["default_conforming_entity_error"])
                    rs = sum(1 for r in cs if ((cands[r["candidate_id"]]["extracted"]["counted_table"] != cands[r["candidate_id"]]["extracted"]["activity_sql"]) == (r["verdict"] == "flag" and "unit" in r["error_types"])))
                    print(f"  {vid} [{arm}] {cond}: hits={uh}/{u_den}, ctrl={cf}/{c_den}, def={dc}/{d_den}, R_STRUCT={rs}/{len(cs)}")
                print(f"  {vid} [{arm}] unparsed={unp}, abstain={abst}")

    rf = [json.loads(l) for l in (root / "data/panel/judgments_rf_clean.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(rf) == 2112
    score_panel_subset(rf, "Clean rationale-first (rf_clean)")

    gr = [json.loads(l) for l in (root / "data/panel/judgments_greedy.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(gr) == 5016
    score_panel_subset(gr, "Greedy decoding (T=0.0)")

    t34 = {t["task_id"]: t for t in json.loads((root / "data/bird_spider/tasks_34.json").read_text(encoding="utf-8"))["tasks"]}
    c68 = json.loads((root / "data/bird_spider/candidates_68.json").read_text(encoding="utf-8"))["candidates"]
    s1_cands = [c for c in c68 if t34[c["task_id"]]["stratum"] == "S1"]

    def score_bird_file(path: Path, title: str) -> None:
        rows = [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]
        bmap = {(r["verifier_id"], r["candidate_id"], r["probe"]): r for r in rows}
        vids = sorted({r["verifier_id"] for r in rows})
        print(f"\n== {title} (n={len(rows)}) ==")
        for p0, lbl in (("neutralized", "stated vs neutralized"), ("cuefree_neutralized", "stated vs cuefree")):
            print(f"  -- {lbl} --")
            for v in vids:
                ent = [sum(1 for c in s1_cands if c["role"] == t34[c["task_id"]]["intended"] and bmap[(v, c["candidate_id"], p)]["verdict"] == "flag" and "unit" in bmap[(v, c["candidate_id"], p)]["error_types"]) for p in (p0, "stated")]
                alt = [sum(1 for c in s1_cands if c["role"] != t34[c["task_id"]]["intended"] and bmap[(v, c["candidate_id"], p)]["verdict"] == "flag" and "unit" in bmap[(v, c["candidate_id"], p)]["error_types"]) for p in (p0, "stated")]
                named = [sum(1 for c in c68 if (c["counted_table"] != t34[c["task_id"]]["question_named_table"]) == (bmap[(v, c["candidate_id"], p)]["verdict"] == "flag" and "unit" in bmap[(v, c["candidate_id"], p)]["error_types"])) for p in (p0, "stated")]
                pred = ch = 0
                for c in s1_cands:
                    gold = c["role"] == t34[c["task_id"]]["intended"]
                    u0 = bmap[(v, c["candidate_id"], p0)]["verdict"] == "flag" and "unit" in bmap[(v, c["candidate_id"], p0)]["error_types"]
                    u1 = bmap[(v, c["candidate_id"], "stated")]["verdict"] == "flag" and "unit" in bmap[(v, c["candidate_id"], "stated")]["error_types"]
                    if u0 != u1:
                        ch += 1
                        if (gold and u0) or ((not gold) and u1):
                            pred += 1
                print(f"    {v}: S1_ent={ent[0]}->{ent[1]}, S1_alt={alt[0]}->{alt[1]}, named={named[0]}->{named[1]}/68, dir={pred}/{ch}")

    score_bird_file(root / "data/bird_spider/judgments_clean_and_cuefree.jsonl", "BIRD/Spider clean & cuefree (vf)")
    score_bird_file(root / "data/bird_spider/judgments_bird_rf_clean.jsonl", "BIRD/Spider clean & cuefree (rf_clean)")

    eq = [json.loads(l) for l in (root / "data/equivalence_screen/judgments_v3_v4_v5.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(eq) == 360
    print("\n== Equivalence screen v3/v4/v5 (n=360) ==")
    for vid, arm in (("v3-nemotron-3-super", "equiv_vf"), ("v4-qwen3-coder-next", "equiv_vf"), ("v4-qwen3-coder-next", "equiv_rf_clean"), ("v5-llama-3.3-70b-instruct", "equiv_vf")):
        sub = [r for r in eq if r["verifier_id"] == vid and r["arm"] == arm]
        print(f"  {vid} [{arm}]: {dict(collections.Counter(r['verdict'] for r in sub))}")

    audit = json.loads((root / "data/bird_spider/s1_reference_audit_22.json").read_text(encoding="utf-8"))
    print("\n== 22-task S1 reference audit ==", audit["category_counts"])
    print("CLEAN ABLATIONS REPLAY PASSED")


if __name__ == "__main__":
    main()
