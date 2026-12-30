# Counting-unit diagnostics for LLM SQL verifiers: released resources

This package accompanies the paper "What Counts as One? A Diagnostic Resource for Verifying Counting Queries" by Sobhan Ebrahimi Azar, Yash Devkota, Samyam Aryal, Mohsen Larni and Kazem Taghva (University of Nevada, Las Vegas). Yash Devkota and Samyam Aryal contributed equally. It contains the study's released judgments, a standalone extractor of counting grain for SQL, and a scorecard for LLM SQL verifiers.

- **Repository:** https://github.com/sobhanebr/what-counts-as-one
- **Requirements:** Python 3.10 or later, standard library only.
- **Quick start:** `tutorials/QUICKSTART.md`.
- **Verify:** `sha256sum -c SHA256SUMS && python3 -X utf8 tests/selfcheck.py && python3 -X utf8 tests/check_author_review.py && python3 -X utf8 tools/replay_clean_ablations.py .`. On Windows use `python` in place of `python3`.
- **Supplementary analyses:** [data schema](docs/DATA_SCHEMA.md), [protocol](docs/PROTOCOL_DETAILS.md), [repeat and response-order results](docs/REPEAT_ORDER_REPLAY.md), and [external selection and equivalence details](docs/EXTERNAL_AND_EQUIVALENCE.md). Replay the supplementary counts with `python -X utf8 tools/replay_lodo.py .`, `python -X utf8 tools/replay_repeat_order.py .`, `python -X utf8 tools/check_external_and_equivalence.py .`, and `python -X utf8 tools/replay_clean_ablations.py .`.

The release contains 14,058 primary parsed verdicts, 11,389 parsed repeat/order verdicts, and 8,898 parsed clean-prompt, greedy-decoding, and extended equivalence verdicts (34,345 parsed verdicts out of 34,368 total records; 23 unparsed records across all arms, never imputed). All scored results can be replayed on CPU with standard-library Python.

## Contents

| Component | Path | Records |
|---|---|---|
| Authored diagnostic panel | `data/panel/tasks.json`, `data/panel/candidates.json` | 48 fictional counting tasks, 528 candidate SQL queries with reference labels and extracted grain |
| Panel prompts | `data/panel/prompts.jsonl`, `data/panel/prompts_rf_clean.jsonl` | 2,640 primary verdict-first prompts + 1,056 clean rationale-first prompts |
| Panel judgments | `data/panel/judgments.jsonl`, `data/panel/judgments_v4_v5.jsonl` | 13,200 primary records (13,198 parsed across 5 verifiers; 2 Qwen RESTATEMENT errors) |
| Panel repeats & order | `data/panel/judgments_repeat_and_order.jsonl` | 10,032 records (10,029 parsed, 19 abstentions) |
| Panel clean `rf_clean` & greedy | `data/panel/judgments_rf_clean.jsonl`, `data/panel/judgments_greedy.jsonl` | 2,112 clean rationale-first records (all parsed) + 5,016 `T=0.0` greedy records (4,998 parsed; 18 timeouts) |
| Two-reader wording review | `data/author_review/records.jsonl`, `corrections.json`, `summary.json`; `tests/check_author_review.py` | 480 records: two readers on the same 240 views (48 tasks × 5 conditions). 96 table choices of `REVIEWER_1` were restored, not observed. Original and final answers are kept side by side; `corrections.json` lists the three corrected fields |
| Paired natural-question probe | `data/bird_spider/` | 34 BIRD/Spider tasks, 68 candidates, 136 primary + 204 clean/cuefree + 204 `rf_clean` prompts; 680 primary + 1,360 repeat + 1,020 clean/cuefree + 408 `rf_clean` verdicts; `s1_reference_audit_22.json` |
| Structural grain screen | `data/catalog/` | Aggregate statistics over 22,802 BIRD/Spider questions; 331 strict-core multi-table COUNT cases; 65 grain-orthogonal cases |
| Equivalence screen | `data/equivalence_screen/` | `judgments.jsonl` (180 primary verdicts on 5 QED/Calcite pairs) + `judgments_v3_v4_v5.jsonl` (360 verdicts on Nemotron, Qwen `vf`/`rf_clean`, Llama) |
| Grain extractor & scorecard | `tools/` | `sql_grain_extractor.py`, `evaluate_verifier.py`, `validate_judgments.py`, `witness_db.py`, replay scripts |
| Witness DBs & tutorials | `data/panel/witnesses.json`, `tests/selfcheck.py`, `tutorials/` | Constraint-valid witness DBs, CPU self-check, `replay_t01.py`, `QUICKSTART.md` |

**Verifiers and decoding.** The five verifiers are GPT-OSS-120B, Gemma-4-31B-it, Nemotron-3-Super, Qwen3-Coder-Next and Llama-3.3-70B-Instruct; `data/verifiers.json` gives the pinned revisions and sampling settings. Decoding used each vendor's sampling settings (temperature 1.0, or 0.6 for Llama-3.3), with one recorded draw per cell and a fixed per-cell seed, so it is not deterministic. Qwen3-Coder-Next and Llama-3.3 have no reasoning channel. Qwen3-Coder-Next alone was served with a structured-output grammar that disallows whitespace outside JSON strings, after a first attempt under the default grammar was stopped because some outputs ran to the token limit in whitespace; that attempt is not released or scored. Repeating a run gives a new sample, not the same output.

**Grain extractor naming.** `grain_extractor_core.py` is a byte copy of the extractor audited in the paper. On the panel it recovers the constructed counted table for 528 of 528 candidates. On the 68 BIRD/Spider candidates it resolves 53, all correctly. It returns `None` for the other 15 (aggregates such as `COUNT(col)` or ratios) and never guesses.

Its COUNT(*) sub-form names map to the paper's terms as follows:

| Extractor name | Paper term |
|---|---|
| `OUTER_JOIN` | primary-key join |
| `WHERE_EXISTS` | `EXISTS` |
| `WHERE_IN_ON_KEY` | key `IN` |
| `DERIVED_ONE_ROW_PER_KEY` | one-row-per-key derived table |

## Provenance and integrity

`scripts/build_release.py` documents how the original release data were derived from the study's sealed artifacts, with source hashes checked before reading. Regeneration requires the corresponding sealed development inputs; they are outside this distribution. The supplemental documents and replay tools use the shipped artifacts.

- **`MANIFEST.json`:** lists every release file with its size and sha256, and the derivation of the wording-review files.
- **`SHA256SUMS`:** covers every release file.
- **Anonymity gate:** the build stops if any release file contains a local username, hostname or absolute path.

## Interpretation of resource records

- **Construction-relative reference:** the panel's reference labels are relative to how the panel was built. A single AI constructor authored the tasks, the intended units and the labels.
- **Two-reader wording review:** two authors read the 48 panel requests and the added sentences. Both read all 24 entity requests as counting activity rows, judged the same 8 requests open, and found the intended unit in all 96 unit-stated views. They differed on whether repeating a date restriction says anything about what to count (`REVIEWER_1`: no in 48/48; `REVIEWER_2`: implies in 46/48), after differently worded questions. The disagreement is kept, not resolved. The records describe how two people from the author team read the wording. They are not gold labels and are separate from the executable-witness checks of the SQL. See [the protocol](docs/PROTOCOL_DETAILS.md#wording-review).
- **Author readings:** the T1 classification of BIRD gold queries and the doubtful-gold notes are the authors' audit readings.
- **Partial neutralization:** the neutralized BIRD/Spider prompts replace only the head unit noun and edit the evidence notes, so the remaining wording still reveals the unit in part.
- **Screen scope:** the structural screen releases aggregate counts and case lists, not a per-question extraction for all 22,802 questions. Running `tools/sql_grain_extractor.py` over a benchmark reproduces such a catalog.
- **Added verifiers differ in configuration:** Qwen3-Coder-Next and Llama-3.3 differ from the other three in vendor, size, reasoning channel and, for Llama, temperature, so differences among verifiers cannot be attributed to any one of these.
- **Not general:** none of these are general error rates or a ranking of verifiers.

Licences: see `LICENSE.md`.
