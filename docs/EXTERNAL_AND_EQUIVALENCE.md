# External probe and equivalence screen: selection and evaluation details

Scope is the saved, released primary judgment matrix. No model calls, additional execution on BIRD/Spider databases, or alterations to sealed data were made. The numerical checks are reproducible with `python -X utf8 tools/check_external_and_equivalence.py .`; the saved output `external_equivalence_recomputed.json` records the source hashes and counts. Screening and proof-construction details come from the named historical scripts and reports below, reviewed as source, rather than from a new full-corpus or prover run.

## External probe: selection and candidate construction

The catalog is a **union of three source paths**, so the 65 cases are not a straightforward 65-case subset of the 331-case strict catalog.

1. The strict (case-sensitive) extractor pass screened 22,802 source question–SQL records, retaining 331 cases with a supported outer `COUNT(*)` or `COUNT(DISTINCT ...)` over multiple tables, a resolved counted table, declared FK adjacency, and clean coverage of the SQL fragment. A separate case-folded inventory exists but does not define the 331.
2. Of the 331, the scoping script retained 71 with a heuristic unit phrase naming the counted table and a distinguished any-literal predicate table different from that table. The word test uses the intersection of singularized table-name components and up to four words after a count phrase. The distinguished predicate table comes from the restricted SQL extractor. Rewrite M1 substitutes the outer count with `COUNT(DISTINCT predicate_table.pk)`, or `COUNT(*)` when no single-column key is available. On the benchmark files M1 returned a different count in 54/71 cases (45 BIRD, 9 Spider): 13 with a predicate-bearing FK child of the counted table, 32 with a predicate-bearing FK parent, and 9 without a direct declared FK link. The first group formed 13 S1 cases and the second formed 32 S2. The latter group includes 26 parent counts of 1 and six parent counts greater than 1, retained as the nontrivial S2 subset. M2, dropping DISTINCT, was also checked for scoping, but the S1/S2 source selection above is based on M1.
3. Nine additional, deduplicated relaxed Gate-3 cases supplied the rest of S1. Those originate in a prior mechanically perturbed BIRD pool, including a broader query shape than the strict catalog. Their alternative replaces each `COUNT(DISTINCT x)` by `COUNT(x)`, preserving the reference text otherwise, and its first returned value is checked against the saved earlier mutant result. S1 therefore totals 22 cases.
4. A separate scan of suspected natural mismatches supplied 11 strict execution-divergent T1 cases. The alternate count uses the declared key of the named table (or a suitable FK path as documented in the source); there are six author-read clear contradictions and five other cases. This uses reading-based labels, with some cases outside the initial 132-word-test mismatch set. The final T1 subset retains only the six clear readings.

Thus `65 = 22 S1 + 32 S2 + 11 T1`. The paired stress test retains `34 = 22 S1 + 6 unpinned S2 + 6 clear T1`; the 31 excluded are 26 pinned S2 and 5 T1 cases that were not classified clear. For each retained pair the original probe construction checked one returned row and different first values on the shipped database. That is an execution contrast, not a correctness proof. S1 and S2 candidates switch the named one-/many-side grain; the T1 alternatives are constructed repairs to the author-read unit contradiction. The entire screening and selection process mixes deterministic extraction, a count-phrase heuristic, earlier relaxed perturbations, execution, and author readings.

The released inventory and pair records are `data/catalog/scan_statistics.json`, `data/catalog/strict_core_cases_331.jsonl`, `data/catalog/grain_orthogonal_cases_65.jsonl`, `data/bird_spider/tasks_34.json` and `data/bird_spider/candidates_68.json`. Historical selection scripts are outside this distribution.

## Example: B13, BIRD train question 4340, simpson_episodes

Stated request (verbatim):

> Among the episodes which have star score greater than 5, how many episodes have air date in 2008?

Neutralized request (verbatim):

> Among the records which have star score greater than 5, how many qualifying records have air date in 2008?

Unchanged evidence (verbatim): `star score greater than 5 refers to stars > 5; have air date in 2008 refers to air_date LIKE '2008%'`.

Shipped reference:

```sql
SELECT COUNT(DISTINCT T2.episode_id) FROM Episode AS T1 INNER JOIN Vote AS T2 ON T2.episode_id = T1.episode_id WHERE strftime('%Y', T1.air_date) = '2008' AND T2.stars > 5
```

Alternative:

```sql
SELECT COUNT(*) FROM Episode AS T1 INNER JOIN Vote AS T2 ON T2.episode_id = T1.episode_id WHERE strftime('%Y', T1.air_date) = '2008' AND T2.stars > 5
```

The saved execution values are 8 distinct episodes and 40 joined vote rows. This example shows exactly what the intervention does, including the row cue introduced by the neutralized wording. It does not demonstrate complete removal of semantic information. The schema, request/evidence variants, SQL and saved execution values are in `data/bird_spider/`; this review did not re-execute either query.


## Any-error flags and evidence-unchanged sensitivity

All 680 primary external cells are parsed. One reference and one alternative per S1 task; each arrow is neutralized to stated, with denominators of 22 per S1 candidate type and 68 over the complete probe.

| Verifier | S1 reference any flag /22 | S1 alternative any flag /22 | All candidates any flag /68 | S1 changed tags toward stated-unit alignment | S1 with unchanged evidence | S1 with edited evidence |
|---|---:|---:|---:|---:|---:|---:|
| GPT-OSS | 16 → 13 | 15 → 21 | 46 → 48 | 22/22 | 7/7 | 15/15 |
| Gemma | 16 → 14 | 14 → 22 | 44 → 49 | 19/20 | 8/8 | 11/12 |
| Nemotron | 17 → 14 | 15 → 22 | 45 → 49 | 20/25 | 8/11 | 12/14 |
| Qwen | 12 → 15 | 15 → 18 | 35 → 44 | 4/5 | 1/2 | 3/3 |
| Llama | 9 → 10 | 11 → 11 | 22 → 25 | 1/4 | 0/0 | 1/4 |

The evidence-unchanged S1 subset comprises ten tasks: B03, B10, B11, B13, B14, B15, B18, B19, B21 and B22. The 14 evidence edits across the complete probe include 12 S1 cases. The unchanged-evidence subset is still post-hoc and receives the rewritten question, including the explicit “qualifying records” cue. The observed directional shifts for the first three verifiers do not require changing any evidence text; the intervention remains confounded with this question-wording cue. `0/0` means that no unit-tag decision changed and provides no directional evidence.

The same verdict-first schema used by the primary panel was held fixed for these 680 judgments. There was no rationale-first ablation on this external probe, so the observed model-specific shifts, especially for Qwen, remain conditional on this protocol. No extra calls or row-neutral rewriting were made.

## Equivalence screen

The saved QED/Calcite machine check admitted five transformed pairs across four public benchmark bases (nine distinct SQL texts because two pairs share an original):

| Case | Transformation |
|---|---|
| S446-P1 | HAVING count threshold to a WHERE filter over the grouped derived table |
| S550-P1 | `NOT IN` to `NOT EXISTS` |
| S550-P2 | JOIN to an EXISTS semijoin (with the same anti-membership test) |
| S854-P1 | LEFT JOIN/IS NULL anti-join to `NOT EXISTS` |
| B336-P1 | `IN` to `EXISTS` semijoin |

The saved equivalence result is conditional on the translation checks and documented schema, key and null assumptions. QED proved the admitted translated pairs in the corrected run after mapping validation and calibration checks. The admitted pairs and judgments are in `data/equivalence_screen/pairs.json` and `data/equivalence_screen/judgments.jsonl`. The original proof machinery is outside this distribution.

Direct recomputation from `data/equivalence_screen/judgments.jsonl` gives 178 accepts and 2 flags across 180 responses (`2 judges × 9 items × 2 prompts × 5 repeats`). The two flags are GPT-OSS under conservative prompt C2, on opposite members of S446-P1 under different seeds. The original flag is `population` (repeat 1) and the rewrite flag is `unit` (repeat 0). The saved report explains that both raised the tournament-name-versus-edition concern. Each member still has a stable modal accept (4/5). All 20 pair × judge × prompt comparisons have the same stable modal outcome, but two individual repeat outcomes differ from that mode. Calling these “all stable across repeats” needs the modal qualification. Constant modal accepts on a no-negative-control screen are uninformative about useful invariance or accuracy.


## Complete 22-Task S1 Reference Audit (`data/bird_spider/s1_reference_audit_22.json`)

Every S1 shipped reference (`B01`–`B22`) was audited against its question, BIRD evidence note, schema, and all five verifiers' `stated`-condition flags:
- `6/22` unflagged across all five models (`B04, B13, B14, B16, B17, B18`);
- `2/22` isolated single-model false flags by verdict-first Qwen only (`B03` q1261, `B07` q1277);
- `1/22` evidence–question formula tension (`B08` q219);
- `13/22` genuine shipped-reference SQL defects (`B01, B02, B05, B06, B09, B10, B11, B12, B15, B19, B20, B21, B22`), each flagged by 3–5 verifiers.

On the 8 defect-free S1 references (`B03, B04, B07, B13, B14, B16, B17, B18`), `10/10` (GPT-OSS), `10/10` (Gemma), and `10/10` (Nemotron) changed unit-tag decisions move in the predicted direction.

## Clean Non-Fictional Prompt & Row-Cue-Free Neutralization (`data/bird_spider/judgments_clean_and_cuefree.jsonl`)

Replacing `"a fictional SQLite database"` with `"a SQLite database"` across all 680 primary BIRD/Spider cells (with protocol-faithful `enable_thinking=True` for Gemma-4-31B-it and Nemotron-3-Super) preserves S1 directional shifts (`21/23` GPT-OSS, `17/17` Gemma, `16/18` Nemotron, `5/8` Qwen, `1/3` Llama; `609/680` cell-level unit-tag agreement with the frozen run). Removing the `"qualifying records"` / `"records"` noun cue (`cuefree_neutralized`, `340` cells) lowers baseline S1 entity-reference flags (`1, 1, 3` of 22 for GPT-OSS/Gemma/Nemotron), confirming that `"records"` added a row-level cue, while activity-alternative shifts persist (`8/10`, `8/8`, `7/9` predicted direction).

## Rationale-First External Probe (`data/bird_spider/judgments_bird_rf_clean.jsonl`, `408` verdicts)

Running matching-instruction rationale-first (`rf_clean`) on `v4-qwen3-coder-next` and `v5-llama-3.3-70b-instruct` across `stated`, `neutralized`, and `cuefree_neutralized` (`204` verdicts each) lifts Qwen's S1 alignment from `5/8` (`vf`) to `9/12` (`6/7` cue-free; named-unit agreement `43 -> 51/68`; Llama `4/7`, `2/4` cue-free) and eliminates Qwen's isolated `B03`/`B07` `stated`-reference false flags (both accepted with `[]` by Qwen and Llama under `rf_clean`).

## Extended 5-Model Equivalence Screen (`data/equivalence_screen/judgments_v3_v4_v5.jsonl`, `360` verdicts)

Extending the 5-pair QED/Calcite equivalence screen (`9` SQL queries, `2` prompts, `5` repeats = `90` cells/arm) to `v3-nemotron-3-super` (`vf`: `83` accept, `6` flag, `1` abstain), `v4-qwen3-coder-next` (`vf`: `87` accept, `3` flag on `S854-ORIG` C2; `rf_clean`: `88` accept, `2` flag on `S854-ORIG` C1), and `v5-llama-3.3-70b-instruct` (`vf`: `77` accept, `13` flag, flagging `S854-ORIG` `LEFT JOIN/IS NULL` `10/10` times while accepting its `NOT EXISTS` rewrite `10/10` times) shows syntactic invariance varies sharply across non-reasoning verifiers.
