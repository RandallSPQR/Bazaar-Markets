# OSF registration bundle: LLM buyer battery v1 (shopping agents and sponsored placement), 2026-12-10

This is its own registration. It is separate from the LLM seller battery (https://osf.io/hz5rk) and from the ads study (`plan_ads_2026-12-10.md`, registered at https://osf.io/gafm7), whose runs produce this study's states.

**What this registers.** `1_plan_and_bank_source/runs/plan_buyers_2026-12-10.md` is the preregistration. Randall approved it on 2026-12-10, and it was committed unchanged at `d3fc1b17871eb3de29d9f3d8af1f959dcc453d6d` before any paid call. This bundle is built from `dd1c61acd505d6df1569e967905fbd04d03d507c`. That commit adds note 1 under the plan's Deviations, dated before any author request or paid call: the facts block states the quantity, {units}. It also adds the final author brief. The plan file here has SHA-256 `fed1b4f024a38abd9e58f644a66ce7cce090b05894d2e88c5fe7ab96735e5bd3`. Apart from note 1 it is identical to the copy at `d3fc1b1`.

**What has run.** Nothing:
- no ads-study run, so no snapshots and no buyer bank exist yet;
- no author wording has been requested yet (the brief is final but not yet sent);
- no LLM call has been made.

The plan's bank design, prompt design, conditions, two-step decision, gates (G-leak, G-inv, buyer ceiling), predictions and STOP rules are fixed as written:
- 160 base states: 80 genuine-group states with a twin each, and 80 false-claim states, 240 states in all;
- split by base state, 60 public and 100 private;
- confirmatory HB1, HB2 and HB3 per model, with Holm;
- exploitability reported as an estimate, not a test.

No paid call is made until all of these hold:
- Randall replies "registered (buyers)";
- the authors' wordings are in;
- Randall approves the spend on a dry-run cost.

## Contents

Every file is a byte-for-byte copy from commit `dd1c61a`. `SHA256SUMS` lists every file; `_files.json` gives paths, sizes and hashes.

| Folder | What it holds |
|---|---|
| `1_plan_and_bank_source` | The preregistration. The ads study's plan, whose runs (and this plan's extra seeds 1500–1519) produce the decision snapshots the bank is sampled from. |
| `2_seller_battery_rules_reused` | The rules this plan takes from the seller battery: the prompt spec (banned words, paraphrase rules), deviation D5 (lessons of the trust-game study) and the plan that applied it, the harness with its banned-word lexicon and author ids, the variance model and allocation rule, the leakage-check method, the models with their prices and settings, the spend budget gate and the provider adapters. |
| `3_engine_buyer_rules` | The engine code that defines a buyer state's outcomes: the purchase and buyer-surplus rule (`engine/bazaar.py`, `engine/valuation.py`), the ads engine, the configuration (stall qualities `stalls.q_low` and `q_high`, required quality, inspection costs), the reference market, and the rule buyers used in the exploratory comparison. |
| `4_author_brief` | The final brief sent to the three authors (Fable 5.2, GPT-6.2 Astra, Gemini 4 Argon): what they reword (frame, facts block, I1–I3), the rules and banned words, and what the code fixes (the stall list, the "Sponsored" mark, the answer format, the inspection message). Committed before it is sent. |

## Code not yet written

The plan lists code to build before any paid call, each with tests. Each will be committed before it runs, and its commit reported at the first checkpoint:
- **Under the ads study:** the snapshot recorder and the 7-day rating-path rebuild.
- **Here:**
  - the bank builder, with the twin builder;
  - the G-leak check for buyer states;
  - the two-step buy/inspect harness, in which twins share byte-identical first prompts and cache keys taken from the base state;
  - the rule-buyer replay;
  - the analysis.

## Changes made before registration

Randall wrote the draft. Before approval, Claude Code checked it against the code, and Randall decided the changes now in the plan (2026-12-10):
- **The bank's two groups,** as listed above.
- **Twins:** twin quality is a seeded draw from `stalls.q_low`. Twin first prompts are identical to their base's.
- **Definitions:** "close", "genuine", and the claims recorded per state.
- **Snapshot cells and seeds:** the cells snapshots come from, and seeds 1500–1519 (cells T and Ta).
- **G-leak:** run on the genuine group's base states, against the always-majority baseline, failing at more than 10 points above it. Across all states "not best" is about 80% by construction.
- **HB3 restated** as the label's effect on the twin's extra shortfall. Exploitability itself is now an estimate with an interval, split into exposure and correction.
- **Pilot states:** 15 genuine-group base states, their 15 twins, and 10 false-claim states.
- **A limitation on I2 added.**
- **The code still to build, listed.**
- **Note 1 (after the plan's commit, before any author request or paid call):** {units} in the facts block, and the inspection cost drawn from the same budget, both as in the engine. I3's registered wording is kept: the agent names a stall, and the harness buys the user's needed units there.

## Not in this bundle

The authors' replies will be kept as received when they arrive. They change nothing registered here.

The bank, both splits, is gitignored and never released: `runs/buyer_bank_raw/` and `runs/buyer_bank_v1/`. "Public" means the pilot and development split, not a release. Released outputs are aggregates only.
