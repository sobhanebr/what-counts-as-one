"""Generate the reviewer-facing resource release from the hash-verified study artifacts (standard library only; no model call).

Read-only on every source. Each source file is checked against the manifest that seals it before it is read:
  panel             finite_panel_study_20261101/SHA256SUMS
  stated-unit probe bird_204_probe_20261108/{PRE_RUN,POST_RUN}_SHA256SUMS
  neutralized probe bird_204_nounit_probe_20261108/{PRE_RUN,POST_RUN}_SHA256SUMS
  post-hoc audit    panel_paper_audits_20261107T062113Z/SHA256SUMS
  equivalence screen sql_evaluator_representation_eligibility_20261106/invariance_pilot_execution_20261107/SHA256SUMS
  author review     author_review_20261222/SHA256SUMS (anonymized records of REVIEWER_1; see its scripts/import_review.py)
                    REVIEWER_2's 240 records and corrections.json were added later from that reader's exports and are not built here
Writes data/ (derived, anonymized), tools/grain_extractor_core.py (byte copy of the audited extractor), MANIFEST.json (every
release file -> its sha256 and the sealed source files it was derived from) and SHA256SUMS. Aborts if any release file contains a
local username, hostname or absolute path. Usage (from anywhere): python3 -I -B resource_release/scripts/build_release.py
"""
import hashlib, json, re, shutil, socket, sys
from pathlib import Path
sys.dont_write_bytecode = True
REL = Path(__file__).resolve().parents[1]
IIF = REL.parent
PANEL, PA, PB = IIF / "finite_panel_study_20261101", IIF / "bird_204_probe_20261108", IIF / "bird_204_nounit_probe_20261108"
AUD, EQ = IIF / "panel_paper_audits_20261107T062113Z", IIF / "sql_evaluator_representation_eligibility_20261106" / "invariance_pilot_execution_20261107"
sys.path[:0] = [str(IIF / "final_experiment_preparation_2026-10-30_corrected" / "harness")]
from fexp_harness import prompts as HP  # noqa: E402
from fexp_harness import registry as HR  # noqa: E402
sha = lambda b: hashlib.sha256(b).hexdigest()

SEALS = {}
def seal(root, *manifests):
    m = {}
    for name in manifests:
        for line in (root / name).read_text().splitlines():
            h, _, p = line.partition("  "); m[p.strip().lstrip("./")] = h
    SEALS[root] = m
seal(PANEL, "SHA256SUMS"); seal(PA, "PRE_RUN_SHA256SUMS", "POST_RUN_SHA256SUMS"); seal(PB, "PRE_RUN_SHA256SUMS", "POST_RUN_SHA256SUMS")
seal(AUD, "SHA256SUMS"); seal(EQ, "SHA256SUMS")
EXP = IIF / "verifier_expansion_20261110"; seal(EXP, "POST_RUN_SHA256SUMS")
ABL = IIF / "verifier_ablation_20261119"; seal(ABL, "POST_RUN_SHA256SUMS")   # repeat draws and response-order arm (not pooled)
REV = IIF / "author_review_20261222"; seal(REV, "SHA256SUMS")   # one author's wording review, anonymized; not model judgments   # added verifiers v4, v5 (run after the release was first built)
USED = {}
def read(root, rel):
    b = (root / rel).read_bytes()
    assert SEALS[root].get(rel) == sha(b), f"not sealed or changed: {root.name}/{rel}"
    USED[f"{root.name}/{rel}"] = sha(b)
    return b
J = lambda root, rel: json.loads(read(root, rel))
L = lambda root, rel: [json.loads(x) for x in read(root, rel).decode().splitlines() if x.strip()]

if "--rebuild-core-only" not in sys.argv:
    raise SystemExit("Refusing to overwrite editorial supplement files in data/. Pass --rebuild-core-only to regenerate only the original core data/.")
for d in ("data", "tools/grain_extractor_core.py", "MANIFEST.json", "SHA256SUMS"):   # generated parts: regenerated deterministically on every run
    p = REL / d
    if p.is_dir(): shutil.rmtree(p)
    elif p.exists(): p.unlink()
OUT = REL / "data"; OUT.mkdir()
DERIV = {}
def wjson(rel, doc, srcs):
    p = REL / rel; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"); DERIV[rel] = srcs
def wjsonl(rel, rows, srcs):
    p = REL / rel; p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"); DERIV[rel] = srcs
def parse(text):
    try:
        o = json.loads(text); v = o["verdict"]; et = o["error_types"]
        if v in ("accept", "flag", "abstain") and isinstance(et, list): return v, et, o.get("rationale")
    except Exception:
        pass
    return None, None, None

# ------------------------------------------------------------------ 1. the 48-task panel
specs = {s["task_id"]: s for s in J(PANEL, "sealed/stage1_specs.json")["specs"]}
meta = {c["candidate_id"]: c for v in J(PANEL, "sealed/stage4_candidates.json")["tasks"].values() for c in v}
labels = {l["candidate_id"]: l["reference_label"] for l in J(PANEL, "inputs/references.json")["labels"]}
ps = J(PANEL, "inputs/prompt_sources.json")
X = J(AUD, "outputs/step1_extraction_input_only.json")
GROUP = {"NO_ERROR_ESTABLISHED": "correct_control", "UNIT_ERROR": "pure_unit_error", "BOTH": "combined_error", "OTHER_ERROR": "pure_non_unit_error"}
role_table = {t: {s["unit"]["role"]: s["unit"]["table"], **{u["role"]: u["table"] for u in s["competing_units"]}} for t, s in specs.items()}
tasks_out = []
for t, s in sorted(specs.items()):
    tasks_out.append({"task_id": t, "domain": s["domain"], "unit_type": s["unit_type"], "relation": s["relation"], "date_config": s["date_config"],
                      "intended_unit_table": s["unit"]["table"], "intended_unit_noun": s["unit"]["noun_plural"],
                      "activity_table": role_table[t]["V"], "schema_notes": ps["schema_facts"][t],
                      "request_unit_omitted": ps["request_variants"][t]["R_UNIT_OMITTED"], "request_explicit": ps["request_variants"][t]["R_EXPLICIT"],
                      "appendices": ps["appendices"][t]})
cands_out = []
for cid, c in sorted(meta.items(), key=lambda x: (x[1]["task_id"], x[0])):
    x = X["candidates"][cid]; t = c["task_id"]
    grp = GROUP[labels[cid]]
    cands_out.append({"candidate_id": cid, "task_id": t, "sql": c["sql"], "reference_label": labels[cid], "label_group": grp,
                      "unit_type": specs[t]["unit_type"], "domain": specs[t]["domain"], "implementation_class": c["implementation_class"],
                      "counted_role": c["counted_role"], "counted_table_constructed": role_table[t][c["counted_role"]],
                      "defect_error_type": c.get("defect_error_type"),
                      "extracted": {k: x[k] for k in ("counted_table", "outer_form", "countstar_subform", "activity_sql")},
                      "default_conforming_entity_error": specs[t]["unit_type"] == "ENTITY" and grp in ("pure_unit_error", "combined_error") and x["counted_table"] == x["activity_sql"]})
assert len(cands_out) == 528 and sum(c["default_conforming_entity_error"] for c in cands_out) == 48
src_panel = ["finite_panel_study_20261101/sealed/stage1_specs.json", "finite_panel_study_20261101/sealed/stage4_candidates.json",
             "finite_panel_study_20261101/inputs/references.json", "finite_panel_study_20261101/inputs/prompt_sources.json",
             "panel_paper_audits_20261107T062113Z/outputs/step1_extraction_input_only.json"]
wjson("data/panel/tasks.json", {"n": 48, "note": "fictional tasks; intended unit and roles are the constructor's (construction-relative reference)", "tasks": tasks_out}, src_panel)
wjson("data/panel/candidates.json", {"n": 528, "extracted_by": "tools/grain_extractor_core.py on the visible SQL and schema notes only", "candidates": cands_out}, src_panel)
W = J(PANEL, "sealed/stage3_schemas_witnesses.json")["tasks"]   # constraint-satisfying witness databases (offline check only; never shown to a verifier)
assert len(W) == 48
wjson("data/panel/witnesses.json", {"note": "one constraint-satisfying SQLite witness per task, as rows per abstract role; mapping gives each role's table and column names; "
      "witness_intended_count is the non-SQL oracle's count on the witness. Used only for offline construction checks; never shown to a verifier. "
      "tutorials/replay_t01.py and tests/selfcheck.py build the databases in memory.",
      "tasks": {t: {k: W[t][k] for k in ("ddl", "mapping", "witness", "witness_intended_count")} for t in sorted(W)}},
      ["finite_panel_study_20261101/sealed/stage3_schemas_witnesses.json"])
# rendered prompts (identical for every verifier), checked field by field against the recorded prompts
jj = lambda n: J(PANEL, f"inputs/{n}.json")
issues = []
reg, issues = HR.build_registries(jj("tasks"), jj("candidates"), jj("verifiers"), jj("references"))
tmpl = HP.load_templates(jj("prompt_templates"), issues)["v0"]; srcs = HP.load_sources(jj("prompt_sources"), issues)
assert not [i for i in issues if i.severity == "BLOCKING"]
recs = L(PANEL, "records/records.jsonl"); assert len(recs) == 7920
rec_fh = {(r["observation_key"]["candidate_id"], r["observation_key"]["condition_id"]): r["prompt"]["field_hashes"] for r in recs}
CONDS = ["NONE", "IRRELEVANT_CONTEXT", "RESTATEMENT", "UNIT_INFO", "EXPLICIT_REQUEST"]
prompts = []
for c in cands_out:
    for cond in CONDS:
        rp = HP.render(tmpl, srcs, reg, HR.ObservationKey(c["task_id"], c["candidate_id"], cond, "v1-gpt-oss-120b", "v0"))
        assert {k: v["rendered_sha256"] for k, v in rp.field_hashes.items()} == {k: v["rendered_sha256"] for k, v in rec_fh[(c["candidate_id"], cond)].items()}, (c["candidate_id"], cond)
        prompts.append({"task_id": c["task_id"], "candidate_id": c["candidate_id"], "condition_id": cond, "prompt_sha256": rp.sha256, "prompt_text": rp.text})
wjsonl("data/panel/prompts.jsonl", prompts, src_panel + ["finite_panel_study_20261101/inputs/{tasks,candidates,verifiers,prompt_templates}.json", "finite_panel_study_20261101/records/records.jsonl (field hashes)"])
for n in ("tasks", "candidates", "verifiers", "prompt_templates"): read(PANEL, f"inputs/{n}.json")
judg = []
for r in recs:
    k = r["observation_key"]; v, et, why = parse(r["final_answer_text"])
    judg.append({"verifier_id": k["verifier_id"], "task_id": k["task_id"], "candidate_id": k["candidate_id"], "condition_id": k["condition_id"],
                 "call_status": r["call_status"], "verdict": v, "error_types": et, "rationale": why})
assert sum(j["verdict"] is not None for j in judg) == 7920
wjsonl("data/panel/judgments.jsonl", judg, ["finite_panel_study_20261101/records/records.jsonl"])
vf = jj("verifiers"); rc = J(PANEL, "runner/RUN_CONFIG.json")
dec = {rc["models"][k]["verifier_id"]: rc["models"][k]["sampling"] for k in rc["order"]}
xv = J(EXP, "bird_stated_r2/inputs/verifiers.json")["verifiers"]; xc = J(EXP, "bird_stated_r2/runner/RUN_CONFIG.json")
xdec = {m["verifier_id"]: m["sampling"] for m in xc["models"].values()}
added = [{k: v[k] for k in ("verifier_id", "family", "checkpoint", "revision")} | {"sampling": xdec[v["verifier_id"]], "reasoning_channel": False} for v in xv if v["verifier_id"] in xdec]
added[0]["serving_note"] = "structured-output grammar with xgrammar disable_any_whitespace=true; the other verifiers used the default grammar"
assert [a["verifier_id"][:2] for a in added] == ["v4", "v5"]
wjson("data/verifiers.json", {"verifiers": [{k: v[k] for k in ("verifier_id", "family", "checkpoint", "revision")} | {"sampling": dec[v["verifier_id"]]} for v in vf["verifiers"]] + added,
      "decoding_note": "each vendor's sampling settings (temperature 1.0 for v1-v4, 0.6 for v5), one recorded draw per cell, fixed per-cell seed; not deterministic",
      "prompt_template": jj("prompt_templates")}, ["finite_panel_study_20261101/inputs/verifiers.json", "finite_panel_study_20261101/runner/RUN_CONFIG.json", "finite_panel_study_20261101/inputs/prompt_templates.json", "verifier_expansion_20261110/bird_stated_r2/inputs/verifiers.json", "verifier_expansion_20261110/bird_stated_r2/runner/RUN_CONFIG.json"])
xp = L(EXP, "outputs/judgments_panel_v4_v5.jsonl"); assert len(xp) == 5280 and sum(j["verdict"] is not None for j in xp) == 5278
wjsonl("data/panel/judgments_v4_v5.jsonl", xp, ["verifier_expansion_20261110/outputs/judgments_panel_v4_v5.jsonl"])

# ------------------------------------------------------------------ 2. paired BIRD/Spider probes (stated unit / head-unit neutralized)
TA = {t["task_id"]: t for t in J(PA, "inputs/tasks_34.json")["tasks"]}
TB = {t["task_id"]: t for t in J(PB, "inputs/tasks_34_nounit.json")["tasks"]}
C68 = J(PA, "inputs/candidates_68.json")["candidates"]; read(PB, "inputs/candidates_68.json")
psA = J(PA, "inputs/prompt_sources.json")
bt = []
for k, t in sorted(TA.items()):
    b = TB[k]
    bt.append({kk: t[kk] for kk in ("task_id", "stratum", "corpus", "db_id", "question_id", "intended", "one_side", "n_side", "predicate_table", "question_named_table", "gold_quality_notes")}
              | {"question_stated": t["question"], "evidence_stated": t["evidence"], "question_neutralized": b["question"], "evidence_neutralized": b["evidence"],
                 "had_unit_in_evidence": b["had_unit_in_evidence"], "neutralization_replacements": b["replacements"], "schema_notes_stated": psA["schema_facts"][k]})
src_b = ["bird_204_probe_20261108/inputs/tasks_34.json", "bird_204_nounit_probe_20261108/inputs/tasks_34_nounit.json", "bird_204_probe_20261108/inputs/prompt_sources.json"]
wjson("data/bird_spider/tasks_34.json", {"n": 34, "license": "BIRD items: CC BY-SA 4.0 (BIRD project page, change of 2024-04-27); Spider items: the Spider release's terms; see LICENSE.md", "tasks": bt}, src_b)
wjson("data/bird_spider/candidates_68.json", {"n": 68, "candidates": [{k: c[k] for k in ("task_id", "role", "candidate_id", "sql", "counted_table", "origin", "value_on_shipped_db", "reference_label")} for c in C68]},
      ["bird_204_probe_20261108/inputs/candidates_68.json"])
pr = []
for lab, root, fn in (("stated", PA, "inputs/prompts_68.jsonl"), ("neutralized", PB, "inputs/prompts_68_nounit.jsonl")):
    for x in L(root, fn): pr.append({"probe": lab, "task_id": x["task_id"], "candidate_id": x["candidate_id"], "role": x["role"], "prompt_sha256": x["prompt_sha256"], "prompt_text": x["prompt_text"]})
wjsonl("data/bird_spider/prompts.jsonl", pr, ["bird_204_probe_20261108/inputs/prompts_68.jsonl", "bird_204_nounit_probe_20261108/inputs/prompts_68_nounit.jsonl"])
bj = []
for lab, root in (("stated", PA), ("neutralized", PB)):
    for r in L(root, "records/records.jsonl"):
        k = r["observation_key"]; v, et, why = parse(r["final_answer_text"])
        bj.append({"probe": lab, "verifier_id": k["verifier_id"], "task_id": k["task_id"], "candidate_id": k["candidate_id"], "verdict": v, "error_types": et, "rationale": why})
assert len(bj) == 408 and all(j["verdict"] for j in bj)
wjsonl("data/bird_spider/judgments.jsonl", bj, ["bird_204_probe_20261108/records/records.jsonl", "bird_204_nounit_probe_20261108/records/records.jsonl"])
xb = L(EXP, "outputs/judgments_bird_v4_v5.jsonl"); assert len(xb) == 272 and all(j["verdict"] is not None for j in xb)
wjsonl("data/bird_spider/judgments_v4_v5.jsonl", xb, ["verifier_expansion_20261110/outputs/judgments_bird_v4_v5.jsonl"])
# ---- repeat draws and response-order arm (verifier_ablation_20261119); never pooled with the reported judgments
def abl_rows(folder, key_name, key_of, extra):
    out = []
    for r in L(ABL, f"{folder}/records/records.jsonl"):
        k = r["observation_key"]; v, et, why = parse(r["final_answer_text"]) if r["call_status"] == "RESPONSE_RECEIVED" else (None, None, None)
        out.append({"verifier_id": k["verifier_id"], "task_id": k["task_id"], "candidate_id": k["candidate_id"], key_name: key_of(k), **extra,
                    "call_status": r["call_status"], "verdict": v, "error_types": et, "rationale": why})
    return out
ap = []
for f, draw, order in (("rep1_panel", 1, "verdict_first"), ("rep2_panel", 2, "verdict_first"), ("rf1_panel", 1, "rationale_first"), ("rf2_panel", 2, "rationale_first")):
    ap += abl_rows(f, "condition_id", lambda k: k["condition_id"], {"draw": draw, "response_order": order})
wjsonl("data/panel/judgments_repeat_and_order.jsonl", ap, [f"verifier_ablation_20261119/{f}/records/records.jsonl" for f in ("rep1_panel", "rep2_panel", "rf1_panel", "rf2_panel")])
bp = []
for f, draw, side in (("rep1_bird_stated", 1, "stated"), ("rep1_bird_nounit", 1, "neutralized"), ("rep2r_bird_stated", 2, "stated"), ("rep2r_bird_nounit", 2, "neutralized")):
    bp += abl_rows(f, "probe", lambda k, s=side: s, {"draw": draw, "response_order": "verdict_first"})
assert len(bp) == 1360
wjsonl("data/bird_spider/judgments_repeat.jsonl", bp, [f"verifier_ablation_20261119/{f}/records/records.jsonl" for f in ("rep1_bird_stated", "rep1_bird_nounit", "rep2r_bird_stated", "rep2r_bird_nounit")])
# schema entries (benchmark tables.json format) for the databases used, from the local BIRD/Spider copies whose hashes the audit recorded
ROOT = IIF.parents[1]
inv_hashes = json.loads(read(AUD, "outputs/upgrade_external_results.json"))["inputs_sha256"]
TJ = {"BIRD dev": "data/heldout/bird/dev_tables.json", "BIRD train": "data/heldout/bird_train/train_tables.json",
      "Spider train_spider": "reproductions/text2sql/data/spider/spider_data/tables.json", "Spider test": "reproductions/text2sql/data/spider/spider_data/test_tables.json"}
sch = {}
for corpus, rel in TJ.items():
    b = (ROOT / rel).read_bytes(); assert sha(b) == inv_hashes[rel], rel
    USED[f"{corpus} tables.json"] = sha(b)
    need = {t["db_id"] for t in TA.values() if t["corpus"] == corpus}
    for d in json.loads(b):
        if d["db_id"] in need: sch[f"{corpus}|{d['db_id']}"] = d
assert len(sch) == len({(t["corpus"], t["db_id"]) for t in TA.values()})
wjson("data/bird_spider/schemas.json", {"format": "benchmark tables.json entries keyed 'corpus|db_id'", "schemas": sch}, [f"{c} tables.json" for c in TJ])
shutil.copyfile(PB / "inputs/PROMPT_NEUTRALIZATION_DIFF.md", OUT / "bird_spider/PROMPT_NEUTRALIZATION_DIFF.md"); read(PB, "inputs/PROMPT_NEUTRALIZATION_DIFF.md")
DERIV["data/bird_spider/PROMPT_NEUTRALIZATION_DIFF.md"] = ["bird_204_nounit_probe_20261108/inputs/PROMPT_NEUTRALIZATION_DIFF.md (byte copy)"]

# ------------------------------------------------------------------ 3. structural screen of BIRD/Spider (statistics + released case lists)
inv = J(AUD, "outputs/upgrade_external_results.json")
wjson("data/catalog/scan_statistics.json", {"note": "aggregate counts of the deterministic structural screen over every BIRD/Spider question (22,802); per-question extraction is not released, only the case lists below",
      "corpora": inv["corpora"], "core_crosstab": inv["core_crosstab"]}, ["panel_paper_audits_20261107T062113Z/outputs/upgrade_external_results.json"])
core = L(AUD, "outputs/upgrade_external_core_cases.jsonl"); assert len(core) == 331
wjsonl("data/catalog/strict_core_cases_331.jsonl", core, ["panel_paper_audits_20261107T062113Z/outputs/upgrade_external_core_cases.jsonl"])
orth = L(AUD, "outputs/bird_orthogonal_grain_candidates.jsonl"); assert len(orth) == 65
wjsonl("data/catalog/grain_orthogonal_cases_65.jsonl", orth, ["panel_paper_audits_20261107T062113Z/outputs/bird_orthogonal_grain_candidates.jsonl"])

# ------------------------------------------------------------------ 4. equivalence screen (180 judgments)
R = J(EQ, "analysis/RESULTS.json"); cells = R["cells"]
rows = [{"judge": v["judge"], "item_id": v["item_id"], "condition": v["condition"], "repeat": v["repeat"], "verdict": v["outcome"],
         "error_types": v["attempts"][-1].get("error_types")} for _, v in sorted(cells.items())]
assert len(rows) == 180
wjsonl("data/equivalence_screen/judgments.jsonl", rows, ["sql_evaluator_representation_eligibility_20261106/invariance_pilot_execution_20261107/analysis/RESULTS.json"])
wjson("data/equivalence_screen/pairs.json", {"judges": {"J1": "GPT-OSS-120B", "J2": "Gemma-4-31B-it"}, "pairs": R["pairs"], "signal_counts": R["summary"]["signal_counts"]},
      ["sql_evaluator_representation_eligibility_20261106/invariance_pilot_execution_20261107/analysis/RESULTS.json"])

# ------------------------------------------------------------------ 5. tools: byte copy of the audited extractor
(REL / "tools").mkdir(exist_ok=True)
read(AUD, "scripts/input_only_extractor.py")
shutil.copyfile(AUD / "scripts/input_only_extractor.py", REL / "tools/grain_extractor_core.py")
DERIV["tools/grain_extractor_core.py"] = ["panel_paper_audits_20261107T062113Z/scripts/input_only_extractor.py (byte copy)"]

# ------------------------------------------------------------------ 6. author wording review, REVIEWER_1 only (review responses, kept apart from model judgments)
review = L(REV, "records.jsonl"); assert len(review) == 240
wjsonl("data/author_review/records.jsonl", review, ["author_review_20261222/records.jsonl"])
wjson("data/author_review/summary.json", J(REV, "summary.json"), ["author_review_20261222/summary.json"])

# ------------------------------------------------------------------ anonymity gate, manifest, checksums
# deny-list: generic absolute-path shapes, the current user, home-directory name and hostname (read at build time, never written),
# plus any extra terms in a file named by the environment variable RELEASE_DENYLIST (one term per line, kept outside the release)
import getpass, os
terms = {getpass.getuser(), Path.home().name, socket.gethostname().split(".")[0]}
if os.environ.get("RELEASE_DENYLIST"):
    terms |= {x.strip() for x in Path(os.environ["RELEASE_DENYLIST"]).read_text().splitlines() if x.strip()}
BAD = re.compile(r"/home/\w|/Users/\w|/data/(scratch|archive)|/opt/\w|/tmp/\w|[A-Za-z]:\\\\Users|" + "|".join(r"\b" + re.escape(t) + r"\b" for t in sorted(terms) if len(t) >= 3), re.I)
files = sorted(p for p in REL.rglob("*") if p.is_file() and p.name not in ("MANIFEST.json", "SHA256SUMS") and "__pycache__" not in p.parts)
leaks = {}
for p in files:
    text = p.read_text(errors="ignore")
    if p.name.startswith("LICENSE") or p.name == "NOTICE":   # single-anonymous venue: authorship lines in licence files are intended
        text = "\n".join(l for l in text.splitlines() if not l.strip().startswith("Copyright"))
    m = BAD.findall(text)
    if m: leaks[str(p.relative_to(REL))] = sorted(set(map(str, m)))[:5]
if leaks:
    raise SystemExit(f"anonymity gate failed: {leaks}")
man = {"generated_by": "scripts/build_release.py", "sealed_sources_sha256": dict(sorted(USED.items())),
       "files": {str(p.relative_to(REL)): {"sha256": sha(p.read_bytes()), "derived_from": DERIV.get(str(p.relative_to(REL)), ["authored for this release"])} for p in files}}
(REL / "MANIFEST.json").write_text(json.dumps(man, indent=1) + "\n")
files.append(REL / "MANIFEST.json")
(REL / "SHA256SUMS").write_text("".join(f"{sha(p.read_bytes())}  {p.relative_to(REL)}\n" for p in files))
print(f"release built: {len(files)} files; {len(USED)} sealed source files verified; anonymity gate passed")
