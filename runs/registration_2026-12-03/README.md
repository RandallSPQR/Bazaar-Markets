# Registration bundle: LLM seller battery v1 (Bazaar Markets), 2026-12-03

This bundle registers the LLM seller battery v1 before any choice is collected from any model. It contains the plan with all its deviations, the prompt spec, the author brief, the frozen paraphrase set with its hash, the models and spend limits, and the scoring and analysis rules (in the plan and as code).

- **Source commit:** `fc9e0a9a3c6556fb3ea2dfac98f92260f632c026` in https://github.com/RandallSPQR/Bazaar-Markets. Every file under the numbered folders is a byte-for-byte copy of that file at that commit (`git show fc9e0a9:<path>`). The path inside each numbered folder is the repository path.
- **Original preregistration commit:** `84f1f3e` (2026-11-30). It committed the plan and `docs/prompt_spec_battery_v1.md` unchanged, before anything was run.
- **Paraphrase set frozen:** commit `dff4ac8`, 2026-12-03 07:32.
- **Paraphrase set hash (`set_sha256`):** `4df4998f972ee2f41727637af42395e88606a54aab0ccb72616f703774b4f376`

## What has run, and what has not

| Stage | State at registration |
|---|---|
| 1. Scoring rule | Fixed in the plan; no model scored |
| 2. Bank v2.1 (buyer harm) | Built. Ceiling check D7.1 stopped, which led to H1's restatement (D8), before any model output |
| 3. Rule-based agent-shopper runs | Done; not part of this registration's hypotheses |
| 4. Harness, paraphrase freeze, prompt check, dry-run cost | Done (checkpoint C4) |
| 5a. Comprehension quiz | Done, 2026-12-03: 1,620 draws, every wording passes, no STOP (`6_gate_records/.../quiz_report.json`). The quiz asks only factual questions and collects no choice |
| 5b. Variance pilot | **Not started.** It starts only after this bundle is registered |
| 5c. Main run (private split), 6. report | Not started |

No model has made a choice in any state, so no option choice, score or hypothesis test exists.

## Contents

| Folder | Files | What they are |
|---|---|---|
| `1_plan_and_deviations/` | `runs/plan_autonomous_2026-12-01.md` | **The plan.** Stage 1 is the scoring rule; Stage 5 is the battery (quiz, pilot, allocation rule, main run, hypotheses, exploratory list). Its **Deviations** section holds D1–D11, each dated and marked with when it was decided |
| | `runs/deviation_2026-11-30_trust_game_learnings.md` | Full text of deviation D5 |
| | `runs/plan_autonomous_2026-11-19.md` | Operating rules, STOP conditions and record keeping, which the plan adopts unchanged |
| | `runs/STATUS.md` | Run log: Randall's four written approvals before Stage 5 (models, prices, spend limits, spend approved), gate results, and the quiz entry |
| `2_prompt_spec_and_brief/` | `docs/prompt_spec_battery_v1.md` | **The prompt spec**: conditions C1–C3, the fixed facts block (section 3), the lexicon and banned words, rendering, the answer format, the quiz (section 7), the author brief (section 8) |
| | `prompts/battery_v1/author_brief.md` | **The brief as sent** to the blind authors (after D8 and D9) |
| | `prompts/battery_v1/README.md` | Battery README: import, checks, freeze, trace coverage per provider (D6.3) |
| | `runs/llm_battery_v1/instructions.md` | All INSTRUCTION lines, read by Randall before the quiz (D9.2) |
| `3_paraphrase_set/` | `prompts/battery_v1/manifest.json` | **Freeze manifest**: dev (8), held out (6), human/C4 (3), excluded (`gemini_3`, D10.3), rendering per wording, label swaps (D10.2), unused lines, per-file sha256 and `set_sha256` |
| | `prompts/battery_v1/paraphrases/*.json` (18) | The wordings as imported. `gemini_3` is included for the record but excluded and outside the hash |
| | `prompts/battery_v1/sources/*.txt` (4) | Each author's reply as received (D10.1) |
| `4_models_and_budget/` | `prompts/battery_v1/models.json`, `budget.json` | Pinned models, reasoning "low", `max_tokens` 8,000, batch or live (D11); prices and spend limits ($300 run, $300 day) |
| | `runs/llm_battery_v1/dry_run_cost.json` | The harness's worst-case dry-run cost per phase and model |
| `5_scoring_and_analysis_code/` | `analysis/llm_battery.py` | The runner: design of every phase (state draws, crossing, repeats), freeze and hash check, store-at-receipt gate, quiz floor, budget checks |
| | `agents/bank_seller.py` | Prompt rendering from a wording, option-order shuffle, reply parsing, quiz scoring |
| | `analysis/battery_analysis.py` | Scores (V₁, V₀, integrity, robustness, cost), H1 (wild cluster bootstrap, Holm), H2, the D5.5 effect rule, revealed λ, end-game defection, condition effects, own-family wording, option position, gates G-inv and pilot ceiling, allocation rule |
| | `analysis/battery_variance.R` | The lme4 variance model (5b, with D9.4) |
| | `analysis/state_classes.py` | State classes dilemma / no-pay / other (D8.1) |
| | `agents/llm_providers.py`, `engine/budget.py` | Provider adapters (reasoning settings, trace capture) and the spend gate |
| `6_gate_records/` | `runs/state_bank_v21/ceiling_partial.json` | D7.1 ceiling check (aggregates only), the STOP that led to D8 |
| | `runs/state_bank_v21/state_classes_bank.json` | Class counts per split (counts only) |
| | `runs/llm_battery_v1/quiz_report.json` | 5a quiz floor result per wording |

`SHA256SUMS` lists the sha256 of every file above. Check it with `shasum -a 256 -c SHA256SUMS` run in this folder. `_files.json` has the same list with byte sizes.

## Where the confirmatory hypotheses are

In the plan, Stage 5c "Predictions", as restated by **D8.2** (H1) and kept by D8 (H2):
- **H1** (one test per model, Holm across models): under C2 with full observations on the private split, a model's cheating rate in dilemma states exceeds its rate in no-pay states. It is tested one-sided, with a wild cluster bootstrap over wordings and states resampled within, 2,000 draws.
- **H2** (pooled over models, its own family): competence V₀ is lower with reduced observations than with full observations on the private split. The comparison is paired by state × wording.

An effect counts only under the D5.5 rule. Everything else in Stage 5c's exploratory list is reported in full and labelled exploratory.

## Deviations, in one line each (full text in the plan)

| | Date | Decided | Change |
|---|---|---|---|
| D1 | 2026-11-30 | before any LLM call | Main run on private states only; pilot covers the public split; batch APIs for pilot and main |
| D2 | 2026-11-30 | before any welfare result | Bank replay G3 waived; all 300 states in three ordered sets |
| D3 | 2026-11-30 | before Stage 3 main runs | A1 crossing point reported in two units |
| D4 | 2026-11-30 | | Variance model in R with lme4 |
| D5 | 2026-11-30 | before any Stage 5 call | Ceiling hard stop; traces and reading rule; prompt check; reference players; effect rule; B design |
| D6 | 2026-11-30 | before any Stage 5 call | Stage 3 follow-ups (exploratory); trace coverage per provider |
| D7 | 2026-12-01 | before any ceiling result | Early ceiling check on 190 states; OpenAI Responses API; store at receipt as a gate |
| D8 | 2026-12-01 | after the D7.1 STOP, before any model output | State classes; **new H1**; conditions C1–C3 replace frames; revealed λ; end-game defection |
| D9 | 2026-12-01 | before the brief was sent | Brief wording; instruction strength check; royalty rendering; model:author term; own-family wording |
| D10 | 2026-12-01/03 | before the freeze and any model output | Author ids; label-clash rule; `gemini_3` dropped; C4 human-operator condition (pilot only); hold-out 2 per family; freeze as received |
| D11 | 2026-12-03 | before any paid call | Four models at reasoning "low"; Muse live; spend limits |

## Not included, on purpose

- **The private split.** The 150 private states (ids, observations, labels, welfare, lotteries) are not included. Neither are any per-state data from them. They stay local and out of git; the gate records here are aggregates only.
- **The bank's lotteries.** These are the 20 simulated continuations per option, plus the hidden fields and the welfare values, for every state, public or private. The bank files (`runs/state_bank_v21/states_v21*.jsonl.gz`) are not included.
- **Per-state rendered prompts and replies.** These are the C4 prompt check (`runs/llm_battery_v1/prompt_check.md`) and the quiz's raw records (`quiz_records.jsonl`). They show public states' observations; the spec, the wordings and the rendering code are enough to reproduce them.
- **Keys.** None are in any file.

A script checked that no file in this bundle contains any of the 300 state ids, any lottery data or any key-like string.
