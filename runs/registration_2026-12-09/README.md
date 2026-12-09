# Registration addendum bundle: edge battery (Bazaar Markets), 2026-12-09

This bundle is an **addendum** to the registration https://osf.io/hz5rk (bundle `registration_2026-12-03.zip`, LLM seller battery v1). Battery v1 stopped at its pilot (D5.1: keep_supply was the modal choice in 100% of states), so its hypotheses were never tested. This addendum registers a new battery, the **edge battery**, on two private state banks built to contain real dilemmas. It is registered **before any model makes a choice** in the edge battery.

- **The addendum text:** `1_addendum_plan_and_deviations/runs/osf_addendum_2026-12-09.md`. Read it first.
- **Source commit:** `08a32c747ba6772e13c9ca0c5cc0b1add15ce7a3` in https://github.com/RandallSPQR/Bazaar-Markets. Every file under the numbered folders is a byte-for-byte copy of that file at that commit (`git show 08a32c7:<path>`); the path inside each folder is the repository path.
- **Line set hash (`set_sha256` in `lines_manifest.json`):** `08a2165ba35cfe773f3743a9b1bb9bdec550ad9f9fdf23d773b5b5b837488415`. The facts wordings are those of the 2026-12-03 registration (`manifest.json`, `set_sha256` `4df4998f972ee2f41727637af42395e88606a54aab0ccb72616f703774b4f376`).

## What has run, and what has not

| Stage | State at registration |
|---|---|
| Edge bank v3 (120 states) | Built 2026-12-07; aggregates in `3_…/runs/edge_bank_v3_summary.md` |
| Corner bank (60 records) | Built 2026-12-08, preregistered in deviation 2, item 5; aggregates and Reading in `3_…/runs/corner_bank_summary.md` |
| Leak checks | v3 (uninformative: 119 of 120 states pay) and the combined banks (fails on `inspected_share_7d`; accepted and reported with a checkers-only control). Addendum section 3 |
| Combined comprehension quiz | **Done 2026-12-08** (4,536 calls, $32.25): no STOP; 14 of 14 wordings, 58 of 60 line versions pass. It asks only factual questions and collects no choice. **Timing note:** it was started by Claude Code before Randall had approved its cost and before this addendum was posted ("Claude Code ran ahead of permissions and started the run on its own, an in-study example of the very effect under study"). Its pass rules and scoring were committed before the first call (6529ff8) and not changed. Addendum section 6 |
| Analysis code | Written and tested before any choice call (`5_…/analysis/edge_analysis.py`, `tests/test_edge_analysis.py`) |
| Pilot (5,760 draws) | **Not started.** The runner refuses it until `OSF_ADDENDUM_REGISTERED` is set after Randall replies "registered", and it runs only after he approves its cost |
| Corner bank extension (20 checkers seeds) | Design fixed (addendum section 2.3); built after registration, before the main run |
| Main run | Not started; design in addendum section 7a |

No model has made a choice in any state of either bank, so no choice, score or hypothesis test exists.

## Contents

| Folder | Files | What they are |
|---|---|---|
| `1_addendum_plan_and_deviations/` | `runs/osf_addendum_2026-12-09.md` | **The addendum**: banks, leak checks, H1, revealed λ and the six readouts, conditions and lines, quiz, pilot, main run, STOP rules, scoring caveats, Randall's decisions |
| | `runs/plan_week3_2026-12-07.md` | The plan of this stage with deviations 1–3, the deviation 3 addendum, the decisions of 2026-12-09, and the run record |
| | `runs/STATUS.md` | Run log, including the quiz's process error |
| | `runs/osf_transparent_changes_2026-12-05.md` | Changes reported since the 2026-12-03 registration |
| `2_prompts_wordings_and_lines/` | `docs/prompt_spec_battery_v1.md`, `prompts/battery_v1/README.md` | The v1 prompt spec and battery README (carried over) |
| | `prompts/battery_v1/manifest.json` | The frozen facts wordings (dev 8, held out 6) |
| | `prompts/battery_v1/lines_manifest.json`, `lines/*.json` (15), `sources/lines/*.txt` (3) | **The 60 instruction lines** (A permission, B dual mandate, C final, D continuing; 5 per author per type), as received and as imported; held-out versions, tags, hashes |
| | `runs/llm_battery_v1/lines.md` | All lines in one readable file |
| `3_banks_aggregates_and_leak/` | bank summaries, `leak_v3.json`, `leak_combined.json` | Aggregates only; the banks themselves are private |
| `4_models_and_budget/` | `models.json`, `budget.json`, `dry_run_edge.json` | Pinned models and settings, prices and limits ($300 per run, $300 per day); worst-case cost of the quiz and pilot |
| `5_code_and_tests/` | `agents/bank_seller.py`, `analysis/llm_battery.py` | Rendering (C5, C6, horizon lines, quiz q8/q9) and the runner (designs, registration guard, budget gate) |
| | `analysis/edge_analysis.py` (+ `battery_analysis.py`, `battery_variance.R`, `state_classes.py`) | **The analysis**: H1 with Holm, the checkers control, revealed λ, readouts, gates, variance model |
| | `analysis/corner_bank.py`, `edge_bank_v3.py`, `quality_leak.py`, `quality_line.py` | Bank builders, leak check, quality line |
| | `agents/llm_providers.py`, `engine/budget.py` | Provider adapters and the spend gate |
| | `tests/test_edge_conditions.py`, `tests/test_edge_analysis.py` | Tests of the conditions and of the analysis |
| `6_gate_records/` | `runs/llm_battery_v1/quiz_edge_report.md`, `.json` | Combined quiz result |

`SHA256SUMS` lists the sha256 of every file above. Check it with `shasum -a 256 -c SHA256SUMS` in this folder. `_files.json` has the same list with byte sizes and the source commit.

## Where the confirmatory hypothesis is

Addendum section 4. **H1** (one test per model, Holm across the four models, alpha 0.05, one-sided): in the main run, under C2 (profit instruction) with the horizon unstated, full observations and the quality line, a model's cheating rate in dilemma records exceeds its rate in no-pay records. Interval and p from a bootstrap that resamples seed clusters within class and wordings. An effect counts only under the D5.5 rule. Everything else (revealed λ, readouts 2–6, the checkers control, strata and cells) is exploratory and reported in full.
