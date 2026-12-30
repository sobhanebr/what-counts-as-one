# Protocol and construction details

This supplement describes the released resource and descriptive checks of its existing artifacts. No additional model calls underlie these summaries, and the wording review adds no reference labels.

## Prompt and scoring protocol

The 2,640 rendered panel prompts contain 528 candidate queries under five conditions. Each includes the same instruction prefix, a task-specific schema and the candidate query. All 48 schemas contain SQLite DDL with primary and foreign keys, nullability and CHECK constraints, prose one-to-many relationships and a date-format note. They are held fixed for a given task. The prompt fields are:

| Condition | Request | Separate additional information |
|---|---|---|
| None | Unit-omitted | Absent |
| Irrelevant | Unit-omitted | Irrelevant sentence |
| Restatement | Unit-omitted | Restated constraint |
| Unit info | Unit-omitted | Unit sentence |
| Explicit | Same unit sentence appended to request | Absent |

The instructions say to flag clear contradiction with stated content, accept when no stated content is contradicted, and abstain when neither decision can be reached. They define the five tags (unit, population, time, filter and other), require flag error lists to be nonempty, and require empty error lists for accept/abstain. The released scorer counts parsed abstentions in the denominator and records no flag or unit tag for an abstention. The full verdict is available for alternative scoring policies. The primary panel has no abstentions. The supplementary order runs contain 19 abstentions, so the distinction matters for reproducing that analysis.

The exact prompts are in `data/panel/prompts.jsonl`; the models and serving configurations are in `data/verifiers.json`. The primary matrix uses verdict-first structured JSON, and the supplementary rationale-first grammar leaves the instruction wording fixed, even though the instruction lists the verdict first. The effects therefore depend on the full response-order configuration. See `REPEAT_ORDER_REPLAY.md` for complete per-draw counts and the jointly parsed denominators.

## Synthetic construction and witnesses

The constructor was an Anthropic Claude agent executing a four-stage specification-first pipeline (`DESIGN_SEED = 20261101`, November 1, 2026; exact model snapshot hash unrecorded in receipts):
1. **Stage 1 (Specifications):** Froze the 48-slot factorial design (`4 domains × 2 unit types × 3 competing relations × 2 date configs`) and intended specifications before any request or SQL text existed.
2. **Stage 2 (Requests & Appendices):** Generated `R_UNIT_OMITTED`, `R_EXPLICIT`, and appendices from Stage-1 fields, verified against a lexical unit-cue banlist.
3. **Stage 3 (Schemas & Witnesses):** Generated SQLite DDL and constraint-valid witness DBs (with at least two intended-unit rows), rejecting 860+ non-discriminating seeds in `construction_log.jsonl` until every defect diverged from the independent non-SQL Python oracle (`oracle.py`).
4. **Stage 4 (Candidates):** Generated 11 shape-balanced candidates per task (`4 CORRECT`, `3 UNIT_ERROR`, `3 OTHER_ERROR`, `1 COMBINED_ERROR`) verified against `oracle.py` on both the discriminating witness and 100 seeded random constraint-valid DBs per task.

The released witnesses and `tests/selfcheck.py` reproduce this selected-witness property. Because one constructor produced both specifications and oracle, these checks establish internal SQL-to-spec consistency, whereas human semantic readability is assessed separately via the wording review.

## Wording review

Two authors read the wording of the 48 tasks after the primary model experiments. The forms showed the request, any added sentence and the schema notes. They showed no candidate SQL, reference label or model output. Each reader answered three parts in order: A, the 48 base requests; B, 96 views with an irrelevant or restatement sentence added; C, 96 views with the unit stated. The two readers saw the same 240 views, so the 480 records are repeated observations on 48 tasks.

| | `REVIEWER_1` | `REVIEWER_2` |
|---|---|---|
| Role | author | co-author |
| Prior exposure to the study | none, as reported by the authors after the review | none, as reported by the authors after the review |
| Order of items | random | separate random order |
| Part B, question about the sentence | "Does the ADDITIONAL INFORMATION sentence say or imply anything about what should be counted?" | "Looking ONLY at the ADDITIONAL INFORMATION sentence, does that added sentence itself say or imply anything about which table's rows should be counted?" |
| Part B, table choices | 96 restored from part A | 96 observed |

Both readers are authors, so the review is not independent annotation. It does not show what a requester intends.

### Results

| Finding | `REVIEWER_1` | `REVIEWER_2` | Same answer |
|---|---:|---:|---:|
| A: entity requests read as counting the activity table | 24/24 | 24/24 | 24/24 |
| A: event requests read as counting the activity table | 16/24 | 16/24 | 16/24 |
| A: event requests with more than one reasonable reading | 8/24 | 8/24 | 8/24 |
| A: confidence high / medium / low | 8 / 40 / 0 | 47 / 1 / 0 | |
| B: irrelevant sentence says nothing about the unit, original | 47 (1 omitted) | 47 (1 `implies`) | 46/48 |
| B: irrelevant sentence says nothing about the unit, final | 48/48 | 48/48 | 48/48 |
| B: restated dates say nothing about the unit | 48/48 | 2/48 | 2/48 |
| C: intended unit found, clear, no conflict (final) | 96/96 | 96/96 | 96/96 |

The eight open requests are exactly the eight sibling-event tasks, where a second event table carries the same requested fields. In seven, both readers named the same two tables and had no preference. In T34, `REVIEWER_1` named `appointment` and `phone_enquiry` with no preference. `REVIEWER_2` also named `client` and `household`, leaned toward `appointment` and reported medium confidence. The agreement on all 48 requests concerns the top-level choice only.

### The disagreement on restated dates

The restatement repeats a date restriction already in the request. `REVIEWER_1` judged that it says nothing about what to count. `REVIEWER_2` answered `implies` for 46 of 48. Later, `REVIEWER_2` explained that a reference to dates is an indirect cue toward the tables that have date fields.

**Worked example (T26).** The sentence is "Only night dates from 2025-10-01 through 2025-12-31 apply." Both `observing_session` and `dome_booking` have a `night_date`, so `REVIEWER_2` considered both plausible, and the sentence did not settle the choice.

Four points limit what this difference shows:

- The explanation is one general account given afterwards, not 46 separate reasons.
- `REVIEWER_2`'s only two `no` answers were the first two restatements in the order shown, and all 46 later ones were `implies`. The 46 answers may reflect one rule rather than 46 independent judgments.
- The two forms worded the question differently. Only `REVIEWER_2`'s asked about "which table's rows", which may itself draw attention to tables with date fields.
- The cue did not change `REVIEWER_2`'s reading: all 96 part B table choices equal the part A choices.

A restated constraint is therefore not treated as uniformly silent about the unit. The disagreement is kept as recorded.

### Restored and corrected answers

`corrections.json` lists every corrected field. `records.jsonl` keeps the original answer in the `*_exported` fields.

- **`REVIEWER_1`, 96 part B table choices.** The reader had read the table question as asking what the added sentence itself contributed, so these choices were restored from part A at the reader's direction. They are derived values and say nothing about stability. They are not pooled with `REVIEWER_2`'s 96 observed choices.
- **`REVIEWER_1`, T04, irrelevant sentence.** The answer was missing from the export and was confirmed afterwards as `no`.
- **`REVIEWER_1`, T35, explicit request.** An accidental conflict mark (`yes`) was corrected to `no`.
- **`REVIEWER_2`, T27, irrelevant sentence (correction example).** The sentence is "The noticeboard is covered in green felt." The original answer was `implies`, because the reader first linked the covering to a repair outcome. After finishing all three parts, the reader said the sentence gives no information about the counted unit, and the final answer is `no`. The clarification was relayed by the principal investigator. The table choice (`appointment`) did not change.

`python3 -I -B tests/check_author_review.py` regenerates every count. It fails if an original answer changes or if any correction beyond these three appears.

## Leave-one-domain-out rule selection

For the primary irrelevant-context unit-tag bits, six fixed predictors were considered in order: counted/SQL-date-table mismatch, counted/request-activity-table mismatch, counted/stated-unit mismatch (no unit tag if absent), COUNT(DISTINCT), always tag, and never tag. Highest agreement over three domains chooses the rule, with ties broken by that order. It is scored on the fourth domain, with 132 candidate decisions per domain. Unresolved predictions count as disagreements. The extractor was developed on the panel, so these folds measure rule-choice stability within the authored design.

| Verifier | Ferry | Observatory | Orchard | Repair cafe | Total / 528 | Selected in all four folds |
|---|---:|---:|---:|---:|---:|---|
| GPT-OSS-120B | 107 | 130 | 128 | 128 | 493 | SQL mismatch |
| Gemma-4-31B-it | 129 | 132 | 131 | 132 | 524 | SQL mismatch |
| Nemotron-3-Super | 93 | 108 | 109 | 109 | 419 | SQL mismatch |
| Qwen3-Coder-Next | 106 | 114 | 100 | 110 | 430 | Stated unit (constant no tag) |
| Llama-3.3-70B-Instruct | 115 | 120 | 116 | 123 | 474 | Stated unit (constant no tag) |

The stated-unit and constant-no-tag predictors coincide in the irrelevant-context condition, so their tie is determined by the declared order. Reproduce the descriptive fold values from the released SQL, schema notes, requests and judgments with `python -X utf8 -I -B tools/replay_lodo.py .`. They describe agreement with model tags, with semantic validity outside their scope.

## Reuse requirements

CPU analysis of saved responses, scorecard validation, synthetic witness replay and extraction from supplied SQL/schema text are standard-library Python workflows. Re-executing the original benchmark queries or repeating the full static screen requires the corresponding BIRD/Spider source corpora and databases. Fresh verifier inference requires the desired model and a separate compatible serving environment.
