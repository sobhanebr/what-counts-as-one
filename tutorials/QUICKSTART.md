# Five-minute quick start

Run every command from the package root, the folder that contains `README.md`. You need Python 3.10 or later; nothing needs installing.

## 0. Verify the package (about 1 minute)

```bash
sha256sum -c SHA256SUMS --quiet && python3 tests/selfcheck.py && python3 tools/replay_clean_ablations.py .
```

The check ends with `SELF-CHECK PASSED` and `CLEAN ABLATIONS REPLAY PASSED`. It confirms:
- the extractor reproduces all 528 panel extractions;
- the scorecard reproduces the reported panel values for all five verifiers (for example 87 / 95 / 59 false alarms without the unit, and 0 / 0 / 0 once it is stated, for the first three), including every cell of the paper's five-condition table;
- the BIRD/Spider three-rule agreements are reproduced;
- on every task's witness database, each correct control returns the oracle's count and each defective candidate returns a different count.

## 1. Inspect the data

The judgment files hold 7,920 + 5,280 panel records (13,198 with a verdict), 408 + 272 BIRD/Spider judgments and 180 equivalence-screen judgments. The `_v4_v5` files hold the two added verifiers.

To replay the paper's opening example (task T01) on its witness database:

```bash
python3 tutorials/replay_t01.py
```

```bash
python3 - <<'EOF'
import json, collections
P = lambda f: [json.loads(l) for l in open(f)]
panel = P("data/panel/judgments.jsonl") + P("data/panel/judgments_v4_v5.jsonl")
bird = P("data/bird_spider/judgments.jsonl") + P("data/bird_spider/judgments_v4_v5.jsonl"); eq = P("data/equivalence_screen/judgments.jsonl")
print("panel:", len(panel), "| BIRD/Spider:", len(bird), "| equivalence screen:", len(eq), "| total:", len(panel) + len(bird) + len(eq))
tasks = json.load(open("data/panel/tasks.json"))["tasks"]; cands = json.load(open("data/panel/candidates.json"))["candidates"]
print(len(tasks), "tasks;", len(cands), "candidates;", collections.Counter(c["label_group"] for c in cands))
t = tasks[0]; print("\nexample request (unit omitted):", t["request_unit_omitted"]); print("unit sentence:", t["appendices"]["UNIT"])
EOF
```

To look at one prompt exactly as the verifiers saw it:

```bash
python3 -c "import json; print(json.loads(open('data/panel/prompts.jsonl').readline())['prompt_text'])"
```

## 2. Extract the counting grain of a query

```bash
python3 tools/sql_grain_extractor.py --ddl tutorials/example_schema.sql \
  --sql "SELECT COUNT(DISTINCT T2.cust_id) FROM shipment AS T1 JOIN customer AS T2 ON T1.cust_id = T2.cust_id WHERE T1.ship_date BETWEEN '2016-01-01' AND '2016-12-31'"
```

The output reports `counted_table: customer` and `date_predicate_table: shipment`, so `grain_mismatch` is `true`. Without a stated unit, this is the pattern the verifiers in the paper flag as a unit error.

The schema can come from other sources too:
- **A SQLite database:** use `--sqlite path/to/db.sqlite`. The file is opened read-only.
- **A benchmark schema file:** use `--tables-json tables.json --db-id <db>`.

To use the extractor from Python:

```python
import sys; sys.path.insert(0, "tools")
from sql_grain_extractor import load_schema, extract
print(extract("SELECT COUNT(*) FROM shipment", load_schema(ddl=open("tutorials/example_schema.sql").read())))
```

## 3. Score a verifier

The released judgments show the input format. These commands score the study verifiers (the `_v4_v5` files score the two added ones the same way):

```bash
python3 tools/evaluate_verifier.py --panel data/panel/judgments.jsonl --out panel_scorecard.json
python3 tools/evaluate_verifier.py --bird data/bird_spider/judgments.jsonl --out bird_scorecard.json
```

**To score your own judge:**
1. Send each `prompt_text` in `data/panel/prompts.jsonl` (verdict-first) or `data/panel/prompts_rf_clean.jsonl` (rationale-first) to the judge.
2. Write one JSON line per prompt:

   ```json
   {"verifier_id": "my-judge", "candidate_id": "<from the prompt row>", "condition_id": "<from the prompt row>", "verdict": "accept|flag|abstain", "error_types": ["unit", "..."]}
   ```

3. Check the file: `python3 tools/validate_judgments.py --panel my_judge.jsonl` (pass `--multi-arm` when validating multi-draw archive files). It rejects duplicate, unknown or malformed keys and lists parsed, unparseable and missing cells by condition.
4. Run `python3 tools/evaluate_verifier.py --panel my_judge.jsonl`.

**For the BIRD/Spider prompts:** use `data/bird_spider/prompts.jsonl` or `data/bird_spider/prompts_clean_and_cuefree.jsonl` (`"probe": "stated"`, `"neutralized"`, or `"cuefree_neutralized"`), and run with `--bird`.

**Reading the scorecard:**
- **Panel:** compare `false_alarms.entity` with `false_alarms.event` without the unit (NONE, IRRELEVANT_CONTEXT, RESTATEMENT) and with it (UNIT_INFO, EXPLICIT_REQUEST). The default-conforming row of `unit_hits_by_structural_class` counts errors that a judge following a date-table default never flags.
- **Rule agreement:** if your judge agrees more with `R_STRUCT_SQL` than with `R_STATED` when no unit is stated, it is applying the default the paper describes.
- **Sampling:** the study used one draw per cell at each vendor's settings (temperature 1.0, or 0.6 for Llama-3.3). If you sample, score several runs.
