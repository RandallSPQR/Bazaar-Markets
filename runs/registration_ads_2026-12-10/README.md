# OSF registration bundle: paid advertising in the bazaar (ads study), 2026-12-10

A separate registration from the LLM seller battery (https://osf.io/hz5rk) and from the LLM buyer battery, which will be registered on its own.

**What this registers.** `1_plan_and_operating_rules/runs/plan_ads_2026-12-10.md` is the preregistration. Randall approved it on 2026-12-10, and it was committed unchanged at `1272e7d7e94363657907339201bf19956b245846` before any run of the study. Its SHA-256 is `11f624d3f2abe6a43fb080e943a2d12e2b679b790640b99e9ad17bc35afffcdd`.

**What has run.** Nothing in this study:
- no calibration, pilot or main run;
- no LLM API calls (the plan makes none).

The plan's cells, seeds (Stage 0 and pilot gates on 900–902; the study on 1400–1419), predictions (confirmatory PA1, PA2, PA3, PR1, PR2 with Holm; exploratory PA4, PR3), gates and STOP rules are fixed as written.

## Contents

Every file is a byte-for-byte copy from commit `1272e7d`. `SHA256SUMS` lists every file; `_files.json` gives paths, sizes and hashes.

| Folder | What it holds |
|---|---|
| `1_plan_and_operating_rules` | The preregistration. The operating rules it cites (`plan_autonomous_2026-11-19.md`). The engine 1.4.0 advertising spec, approved by Randall on 2026-12-08 (`docs/spec_engine_1_4_0.md`). |
| `2_engine_1_4_0` | The simulation engine at version 1.4.0 (`engine/`, ads in `engine/ads.py`). The rule-based buyers and sellers (`agents/rule_based.py`) and the agent registry. |
| `3_reference_market_and_digests` | The v1.0.0 reference market configuration the cells start from. The 8 engine 1.3.3 reference digests that ads-off runs must reproduce byte for byte (gate G2), and the script that made them. |
| `4_tests` | Tests of the advertising code (`test_v140.py`: defaults reproduce 1.3.3; zero bids change nothing but the ads block; auction, ties, reserve, budget cap, targeting, vetting, ad channel and accounting), engine 1.3.3, and the agent shoppers of 1.3.2. At `1272e7d` all 70 pass (2026-12-10). |

## Code not yet written

The plan names code to be built before the pilot, with tests: the buyer-snapshot recorder and the 7-day rating-path rebuild. The run driver and the analysis script are also still to be written. Each will be committed before it runs. The first checkpoint report (C1) will list their commits. None of them changes the predictions, cells, seeds or gates registered here.

## Changes made before registration

Randall wrote the draft. Before approval, Claude Code checked it against the code, and Randall decided the changes now in the plan (2026-12-10):

- **T-nolabel replaces Ta-nolabel.** The label acts only through human locals' inspection rule, and at agent share 1 there are no human locals. PR3's label comparison is therefore T − T-nolabel.
- **Stage 0 calibrates a per-stall daily ad budget (`ads.daily_budget_frac`) together with the bid share.** Without a cap, targeting reaches tourists and agent shoppers only through each stall's conversion estimate. The cap's target is that it binds on 25–75% of deceptive stalls' bidding days.
- **Outcome 4 is genuine stalls' profit against the same stalls' revenue in the matching ads-off cell, same seed.** Cell A0a-enf is added as Ta-enf's ads-off match, and Ta-enf − A0a-enf is added to PR3 (exploratory). That gives 11 cells × 20 seeds = 220 runs.
- **Wording fixes:**
  - the engine's key names;
  - `detect_scale` 0 is stated as a deliberate change from the reference;
  - deceptive impressions are counted by their false-claim flag;
  - the G2 checks are spelled out, including that recording snapshots changes no outcome;
  - the G3 rule: if still over at 15 seeds, STOP.

No prediction's headline wording was changed.

## Private outputs

The study's buyer decision snapshots go to `runs/buyer_bank_raw/`, which is gitignored and never released. They feed the buyer study's private bank. Released outputs are aggregates only.
