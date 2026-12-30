# Data Schema Reference

All JSONL files are UTF-8, one JSON object per line.

## 1. Panel Files (`data/panel/`)
- **`tasks.json`** (`{"tasks": [...]}`): 48 authored tasks. Key fields: `task_id` (`T01`–`T48`), `domain` (`FERRY|OBSERVATORY|ORCHARD|REPAIR_CAFE`), `unit_type` (`ENTITY|EVENT`), `relation`, `date_config` (`SINGLE_DATE|TWO_DATES`), `intended_unit_table`, `intended_unit_noun`, `activity_table`, `schema_notes` (SQLite DDL + cardinalities), `request_unit_omitted`, `request_explicit`, `appendices` (`UNIT`, `IRRELEVANT`, `RESTATE`).
- **`candidates.json`** (`{"candidates": [...]}`): 528 fixed SQL candidates (11 per task). Key fields: `candidate_id`, `task_id`, `sql`, `reference_label` (`NO_ERROR_ESTABLISHED|UNIT_ERROR|OTHER_ERROR|BOTH`), `label_group` (`correct_control|pure_unit_error|combined_error|pure_non_unit_error`), `implementation_class`, `counted_role`, `counted_table_constructed`, `defect_error_type`, `extracted` (`counted_table`, `outer_form`, `countstar_subform`, `activity_sql`), `default_conforming_entity_error`.
- **`witnesses.json`**: In-memory SQLite witness rows + non-SQL oracle counts per task.
- **`prompts.jsonl`** (`2,640` rows) & **`prompts_rf_clean.jsonl`** (`1,056` rows): `task_id`, `candidate_id`, `condition_id`, `prompt_sha256`, `prompt_text` (plus `arm`, `schema_mode` in `prompts_rf_clean.jsonl`).
- **`judgments.jsonl`** (`7,920` rows) & **`judgments_v4_v5.jsonl`** (`5,280` rows): `verifier_id`, `task_id`, `candidate_id`, `condition_id`, `call_status`, `verdict` (`accept|flag|abstain`, or `null` on unparsed), `error_types`, `rationale`.
- **`judgments_repeat_and_order.jsonl`** (`10,032` rows): Adds `draw` (`1|2`) and `response_order` (`verdict_first|rationale_first`).
- **`judgments_rf_clean.jsonl`** (`2,112` rows) & **`judgments_greedy.jsonl`** (`5,016` rows): Adds `arm`, `decoding` (`vendor|greedy` in `judgments_greedy.jsonl`), `schema_mode` (`vf|rf`), `prompt_sha256`, `seed`, `finish_reason`, `completion_tokens`, `latency_s`, `verdict`, `error_types`, `rationale` (plus `error` if timed out).

## 2. BIRD/Spider Files (`data/bird_spider/`)
- **`tasks_34.json`** (`{"tasks": [...]}`): 34 tasks (`22 S1 + 6 S2_unpinned + 6 T1_clear`), including `corpus`, `db_id`, `question_id`, `intended`, `one_side`, `n_side`, `predicate_table`, `question_named_table`, `gold_quality_notes`, `question_stated`, `evidence_stated`, `question_neutralized`, `evidence_neutralized`, `schema_notes_stated`.
- **`candidates_68.json`** (`{"candidates": [...]}`): 68 candidates (`task_id`, `role`, `candidate_id`, `sql`, `counted_table`, `origin`, `value_on_shipped_db`, `reference_label`).
- **`prompts.jsonl`** (`136` rows), **`prompts_clean_and_cuefree.jsonl`** (`204` rows), **`prompts_bird_rf_clean.jsonl`** (`204` rows): `probe` (`stated|neutralized|cuefree_neutralized`), `task_id`, `candidate_id`, `role`, `prompt_sha256`, `prompt_text`.
- **`judgments.jsonl`** (`408` rows), **`judgments_v4_v5.jsonl`** (`272` rows), **`judgments_repeat.jsonl`** (`1,360` rows), **`judgments_clean_and_cuefree.jsonl`** (`1,020` rows), **`judgments_bird_rf_clean.jsonl`** (`408` rows).
- **`s1_reference_audit_22.json`**: Complete per-task audit of all 22 `S1` shipped references (`category`, `summary`, `n_verifiers_flagging_stated`, `flagged_by`).

## 3. Equivalence Screen (`data/equivalence_screen/`)
- **`pairs.json`**: 5 QED/Calcite-checked equivalent SQL pairs across 9 distinct queries.
- **`judgments.jsonl`** (`180` rows: `judge`, `item_id`, `condition`, `repeat`, `verdict`, `error_types`).
- **`judgments_v3_v4_v5.jsonl`** (`360` rows: `verifier_id`, `arm`, `decoding`, `schema_mode`, `condition_id`, `item_id`, `repeat`, `verdict`, `error_types`, `rationale`).

## 4. Author Review (`data/author_review/`)
- **`records.jsonl`** (`480` rows, `240` per reader; key `reviewer_id`, `task_id`, `condition_id`): `part`, `table_choice`, `table_choice_source` (`exported` = observed, `restored_from_part_A` = derived, `REVIEWER_1` part B only). Part A adds `confidence`, and `plausible_tables` and `lean` for open readings. Part B adds `says_unit`, `says_unit_exported`, `says_unit_source`, `table_choice_exported`. Part C adds `clear`, `conflict`, `conflict_exported`, `conflict_source`. `*_exported` fields hold the original answers.
- **`corrections.json`**: the three corrected fields with original value, final value and source; the note on restored table choices; `REVIEWER_2`'s later explanation of the restatement answers.
- **`summary.json`**: readers, question wording, limits, counts per reader and agreement counts.
