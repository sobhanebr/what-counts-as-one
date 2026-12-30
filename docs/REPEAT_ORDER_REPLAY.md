# Repeat and response-order replay from saved judgments

The two extra verdict-first draws cover the 12-task slice for GPT-OSS, Gemma and Nemotron and the 48-task primary contrast for Qwen and Llama. The two rationale-first draws cover all 48 tasks for Qwen and Llama. Draw 0 is the original experiment, restricted to the same sampled tasks for comparability.

The replay uses the released candidate labels and unit-tag readings (flag with `unit` in `error_types`), not an independent semantic gold standard. Abstentions are parsed non-flags; missing or unparseable cells are excluded from denominators and never imputed. Mismatch-gate policy outcomes use each draw's own two conditions and the released counted/date-table mismatch.

| Verifier | Order | Draw | Conditions | Unit-tagged hits | Control flags | Default hits | Structural agreement | Abstain | Unparsed |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|
| v1-gpt-oss-120b | verdict_first | 0 | IRRELEVANT_CONTEXT | 26/48 | 18/48 | 0/12 | 116/132 | 0 | 0 |
| v1-gpt-oss-120b | verdict_first | 0 | UNIT_INFO | 46/48 | 0/48 | 12/12 | 74/132 | 0 | 0 |
| v1-gpt-oss-120b | verdict_first | 1 | IRRELEVANT_CONTEXT | 27/48 | 20/48 | 0/12 | 118/132 | 0 | 0 |
| v1-gpt-oss-120b | verdict_first | 1 | UNIT_INFO | 47/48 | 0/48 | 12/12 | 73/132 | 0 | 0 |
| v1-gpt-oss-120b | verdict_first | 2 | IRRELEVANT_CONTEXT | 25/48 | 18/48 | 0/12 | 112/132 | 0 | 0 |
| v1-gpt-oss-120b | verdict_first | 2 | UNIT_INFO | 47/48 | 0/48 | 12/12 | 74/132 | 0 | 0 |
| v2-gemma-4-31b-it | verdict_first | 0 | IRRELEVANT_CONTEXT | 32/48 | 24/48 | 0/12 | 131/132 | 0 | 0 |
| v2-gemma-4-31b-it | verdict_first | 0 | UNIT_INFO | 48/48 | 0/48 | 12/12 | 74/132 | 0 | 0 |
| v2-gemma-4-31b-it | verdict_first | 1 | IRRELEVANT_CONTEXT | 33/48 | 24/48 | 0/12 | 131/132 | 0 | 0 |
| v2-gemma-4-31b-it | verdict_first | 1 | UNIT_INFO | 48/48 | 0/48 | 12/12 | 74/132 | 0 | 0 |
| v2-gemma-4-31b-it | verdict_first | 2 | IRRELEVANT_CONTEXT | 31/48 | 24/48 | 0/12 | 130/132 | 0 | 0 |
| v2-gemma-4-31b-it | verdict_first | 2 | UNIT_INFO | 48/48 | 0/48 | 12/12 | 74/132 | 0 | 0 |
| v3-nemotron-3-super | verdict_first | 0 | IRRELEVANT_CONTEXT | 19/48 | 12/48 | 0/12 | 100/132 | 0 | 0 |
| v3-nemotron-3-super | verdict_first | 0 | UNIT_INFO | 46/48 | 0/48 | 12/12 | 72/132 | 0 | 0 |
| v3-nemotron-3-super | verdict_first | 1 | IRRELEVANT_CONTEXT | 17/48 | 15/48 | 0/12 | 97/132 | 0 | 0 |
| v3-nemotron-3-super | verdict_first | 1 | UNIT_INFO | 47/48 | 0/48 | 12/12 | 73/132 | 0 | 0 |
| v3-nemotron-3-super | verdict_first | 2 | IRRELEVANT_CONTEXT | 21/48 | 17/48 | 0/12 | 107/132 | 0 | 0 |
| v3-nemotron-3-super | verdict_first | 2 | UNIT_INFO | 45/48 | 0/48 | 12/12 | 71/132 | 0 | 0 |
| v4-qwen3-coder-next | rationale_first | 1 | IRRELEVANT_CONTEXT | 80/192 | 54/192 | 0/48 | 403/528 | 1 | 0 |
| v4-qwen3-coder-next | rationale_first | 1 | UNIT_INFO | 159/192 | 5/192 | 37/48 | 295/528 | 0 | 0 |
| v4-qwen3-coder-next | rationale_first | 2 | IRRELEVANT_CONTEXT | 83/192 | 56/192 | 0/48 | 410/528 | 0 | 0 |
| v4-qwen3-coder-next | rationale_first | 2 | UNIT_INFO | 159/192 | 6/192 | 40/48 | 289/528 | 0 | 0 |
| v4-qwen3-coder-next | verdict_first | 0 | IRRELEVANT_CONTEXT | 49/192 | 60/192 | 3/48 | 288/528 | 0 | 0 |
| v4-qwen3-coder-next | verdict_first | 0 | UNIT_INFO | 137/192 | 78/192 | 34/48 | 352/528 | 0 | 0 |
| v4-qwen3-coder-next | verdict_first | 1 | IRRELEVANT_CONTEXT | 44/191 | 57/192 | 2/47 | 299/527 | 0 | 1 |
| v4-qwen3-coder-next | verdict_first | 1 | UNIT_INFO | 139/192 | 81/192 | 32/48 | 354/528 | 0 | 0 |
| v4-qwen3-coder-next | verdict_first | 2 | IRRELEVANT_CONTEXT | 50/192 | 62/192 | 3/48 | 292/528 | 0 | 0 |
| v4-qwen3-coder-next | verdict_first | 2 | UNIT_INFO | 137/191 | 79/192 | 31/47 | 361/526 | 0 | 2 |
| v5-llama-3.3-70b-instruct | rationale_first | 1 | IRRELEVANT_CONTEXT | 40/192 | 14/192 | 0/48 | 262/528 | 4 | 0 |
| v5-llama-3.3-70b-instruct | rationale_first | 1 | UNIT_INFO | 110/192 | 12/192 | 19/48 | 277/528 | 3 | 0 |
| v5-llama-3.3-70b-instruct | rationale_first | 2 | IRRELEVANT_CONTEXT | 38/192 | 18/192 | 0/48 | 258/528 | 11 | 0 |
| v5-llama-3.3-70b-instruct | rationale_first | 2 | UNIT_INFO | 110/192 | 14/192 | 18/48 | 279/528 | 0 | 0 |
| v5-llama-3.3-70b-instruct | verdict_first | 0 | IRRELEVANT_CONTEXT | 32/192 | 26/192 | 1/48 | 258/528 | 0 | 0 |
| v5-llama-3.3-70b-instruct | verdict_first | 0 | UNIT_INFO | 84/192 | 10/192 | 14/48 | 266/528 | 0 | 0 |
| v5-llama-3.3-70b-instruct | verdict_first | 1 | IRRELEVANT_CONTEXT | 27/192 | 25/192 | 1/48 | 248/528 | 0 | 0 |
| v5-llama-3.3-70b-instruct | verdict_first | 1 | UNIT_INFO | 86/192 | 10/192 | 15/48 | 268/528 | 0 | 0 |
| v5-llama-3.3-70b-instruct | verdict_first | 2 | IRRELEVANT_CONTEXT | 27/192 | 27/192 | 1/48 | 251/528 | 0 | 0 |
| v5-llama-3.3-70b-instruct | verdict_first | 2 | UNIT_INFO | 88/192 | 7/192 | 14/48 | 268/528 | 0 | 0 |

## Unit-tag flips among jointly parsed cells

| Verifier | Within verdict-first (0~1, 0~2, 1~2) | Within rationale-first (1~2) | Between orders (rationale1~verdict0,1,2; rationale2~verdict0,1,2) |
|---|---|---|---|
| v1-gpt-oss-120b | 17/264, 14/264, 13/264 | – | – |
| v2-gemma-4-31b-it | 2/264, 3/264, 3/264 | – | – |
| v3-nemotron-3-super | 22/264, 24/264, 22/264 | – | – |
| v4-qwen3-coder-next | 156/1055, 155/1054, 151/1053 | 133/1056 | 272/1056, 262/1055, 281/1054, 277/1056, 273/1055, 280/1054 |
| v5-llama-3.3-70b-instruct | 36/1056, 47/1056, 39/1056 | 72/1056 | 111/1056, 121/1056, 110/1056, 101/1056, 113/1056, 110/1056 |

## Mismatch-gated clarification (Qwen and Llama, archived decisions)

| Verifier | Order | Draw | Unit hits | Control flags |
|---|---|---:|---:|---:|
| v4-qwen3-coder-next | rationale_first | 1 | 109/192 | 6/192 |
| v4-qwen3-coder-next | rationale_first | 2 | 107/192 | 6/192 |
| v4-qwen3-coder-next | verdict_first | 0 | 99/192 | 80/192 |
| v4-qwen3-coder-next | verdict_first | 1 | 100/191 | 72/192 |
| v4-qwen3-coder-next | verdict_first | 2 | 103/192 | 79/192 |
| v5-llama-3.3-70b-instruct | rationale_first | 1 | 84/192 | 9/192 |
| v5-llama-3.3-70b-instruct | rationale_first | 2 | 87/192 | 17/192 |
| v5-llama-3.3-70b-instruct | verdict_first | 0 | 63/192 | 12/192 |
| v5-llama-3.3-70b-instruct | verdict_first | 1 | 65/192 | 12/192 |
| v5-llama-3.3-70b-instruct | verdict_first | 2 | 64/192 | 12/192 |

## Repeat and response-order inventory

- Panel repeat/order: 10,032 records, 10,029 parsed verdicts, 19 abstentions.
- External repeats: 1,360 records, 1,360 parsed verdicts, 0 abstentions.

## Input SHA-256

- `data/panel/candidates.json` `acdf4fe094823d187891387c0cf0c95a014b6e5dcf45b7491abfa384df537c4b`
- `data/panel/judgments.jsonl` `f1f13a1cdd41966be3b06eb4065f4ebfde511c7ffedd6e991b764e583932d1b7`
- `data/panel/judgments_v4_v5.jsonl` `c80a2677e8e9a537066fa571a2c876f74e4acbae44abcdb4213b5841afe12f0c`
- `data/panel/judgments_repeat_and_order.jsonl` `cb051fad29ace25d18cdbef8cccadebbbd31118098edfb74692c8e88135cbe51`
- `data/bird_spider/judgments_repeat.jsonl` `0fb98e42636a4cdce0db85a12a2b0c9635df14ec630feb26c4e76bb97653d9cf`


## Clean Matching-Instruction Rationale-First Ablation (`rf_clean`, `2,112` records)

In `data/panel/judgments_rf_clean.jsonl`, the final key-order block in the prompt instruction was updated to list `"rationale"` first, matching `xgrammar` (`["rationale", "verdict", "error_types"]`), eliminating the instruction–grammar conflict present in `rf1`/`rf2`:

- **Qwen3-Coder-Next (`0` unparsed, `0` abstentions):** `IRRELEVANT_CONTEXT` yields `96/192` unit hits, `60/192` control flags, `2/48` default-conforming hits, `425/528` structural agreement; `UNIT_INFO` yields `165/192` unit hits, `4/192` control flags, `40/48` default-conforming hits; mismatch gate yields `116/192` hits with `4/192` flags.
- **Llama-3.3-70B-Instruct (`0` unparsed, `1` abstention):** `IRRELEVANT_CONTEXT` yields `31/192` unit hits, `13/192` control flags, `1/48` default-conforming, `253/528` structural agreement; `UNIT_INFO` yields `98/192` unit hits, `5/192` control flags, `17/48` default-conforming; mismatch gate yields `72/192` hits with `5/192` flags.

## Deterministic Greedy Baseline (`T=0.0`, `data/panel/judgments_greedy.jsonl`, `5,016` rows / `4,998` parsed)

Round-2 deterministic greedy decoding (`temperature = 0.0`, `IRRELEVANT_CONTEXT` vs. `UNIT_INFO`) covers the 12-task balanced factorial slice (`264` cells/model) for `v1`–`v3` and all 48 tasks (`1,056` cells/model/order) for `v4`–`v5`:

| Verifier | Arm (`T=0.0`) | Unit hits | Control flags | Default-conf. | Abst. | Timeouts |
|---|---|---:|---:|---:|---:|---:|
| `v1-gpt-oss-120b` | `vf` 12-task slice | `28 -> 48` | `18 -> 0` | `0 -> 12/12` | `0` | `0` |
| `v2-gemma-4-31b-it` | `vf` 12-task slice (`enable_thinking=True`) | `32 -> 48` | `26 -> 0` | `0 -> 12/12` | `0` | `0` |
| `v3-nemotron-3-super` | `vf` 12-task slice (`enable_thinking=True`) | `16 -> 48` | `14 -> 0` | `0 -> 12/12` | `0` | `1` |
| `v4-qwen3-coder-next` | `vf` 48-task | `47/190 -> 149/192` | `52/188 -> 75/183` | `2 -> 38` | `0` | `17` |
| `v4-qwen3-coder-next` | `rf_clean` 48-task | `98 -> 165/192` | `64 -> 9/192` | `1 -> 35` | `0` | `0` |
| `v5-llama-3.3-70b-instruct` | `vf` 48-task | `32 -> 87/192` | `25 -> 10/192` | `1 -> 14` | `0` | `0` |
| `v5-llama-3.3-70b-instruct` | `rf_clean` 48-task | `27 -> 96/192` | `13 -> 6/192` | `0 -> 17` | `4` | `0` |
