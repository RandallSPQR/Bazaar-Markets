# Status: autonomous plan 2026-11-28

Plan: `runs/plan_autonomous_2026-11-28.md`, preregistered at 9751d0c (2026-11-27) and pushed. Aisles rerun (Runs A and B) with fixed costs calibrated to a net-margin target, gain as a share of honest revenue, 9 sampled stalls per seed, fresh seeds. Rules of `runs/plan_autonomous_2026-11-19.md`: 7 workers at normal priority, `caffeinate -i`, blocks ≤ 10 h, STATUS and a ping at each checkpoint. No LLM API calls; no files of the Week 2 battery touched (this plan writes only `analysis/aisles_rerun.py`, `runs/aisles_r_*`, `runs/pilot_aisles_r/`, its summaries, `runs/REPORT_2026-12b.md` and this file). Randall (2026-11-27): push the result commits and any tag at C3. The previous plan's status is archived in `runs/STATUS_2026-11-27.md`.

| | |
|---|---|
| Stage | **plan closed** (C3) |
| Running | nothing |
| Last gate | main run complete 2026-11-28 15:29 |
| Next step | none; open items for Randall in `runs/REPORT_2026-12b.md` |

## Checkpoints

| Checkpoint | When | Result |
|---|---|---|
| C1 | Calibration and pilot passed; launch | 2026-11-27 22:22: STOP at G2m and G4b; 2026-11-28: Randall accepted both (D7, D8); main run launched |
| C2 | Summaries of A and B | 2026-11-28: `runs/aisles_r_A_summary.md` (PA1r, PA2r, PA3r supported), `runs/aisles_r_B_summary.md` (PB1r, PB2r not supported) |
| C3 | `runs/REPORT_2026-12b.md`; push | 2026-11-28: report written; all commits pushed; no tag (tags are Randall's) |

## Log

- 2026-11-27 (evening): engine unchanged at 1.3.1 (no net-margin key needed): the plan's change 1 is made in the calibration script, `analysis/aisles_rerun.py`, with the 1.3.1 keys (fixed_cost_share 1.0, baseline_gross_by_type_cents = the calibrated daily fixed cost by type). Tests: `tests/test_v130.py` and `tests/test_v131.py` 29/29 (the full suite passed at 1.3.1 on 2026-11-26, 9023acf). Smoke test before any result (B|cash20|a0|ds0, seed 900, calibration from seed 900 only): realised genuine net margins 0.0199 / 0.030 / 0.300 against targets 0.02 / 0.03 / 0.30; continued and full chains identical (5 bust days and never).
- 2026-11-27 (evening), deviations of plan 2026-11-28, decided before any result of this plan (also in the script's docstring):
  - **D1 (implementation).** Each bust-out chain continues from a copy of its never chain's state after day b − 1, under the bust-out config, instead of simulating days 1..b − 1 again. The output is the full chain's (the stall behaves as in the never chain before day b); checked chain for chain by gate G2e on the pilot, and before any result on 20 chains of 11-27 cells (all identical, including a stall that exited before its bust-out day). It cuts the run from about 37 h to about 7 h.
  - **D2 (profile).** "Per category, profile and type": in Run A each of the four synthetic profiles (margin × verifiability) at its margin's target (thin 2%, fat 30%); in Run B the realistic profile per category (2%, 3%, 30%). Every stall type is calibrated to its category's target, floored at 0.
  - **D3 (other calibration).** Start cash, the credit limit and the rent tables are calibrated as in plan 2026-11-27 (Run A per cell, Run B per ds), on the plan's calibration seeds 900–904; only the fixed cost comes from the t40 ds 0 α 0 scenario of each profile.
  - **D4 (sample).** 3 genuine stalls per aisle drawn without replacement, `rng.choice(n, 3, replace=False)`, per aisle in the order fish, electronics, designer from one `default_rng([seed, 17])`.
  - **D5 (net margin).** (revenue − unit cost − ad spend − fixed cost) ÷ revenue, a ratio of sums over the type's stall-days in the market.
  - **D6 (gates).** G2 = G2a (1.2.0 defaults reproduce), G2b (cost targets and the fixed cost charged as calibrated), G2c (calibration rerun and recalculation identical), G2e (D1 continuation identity, one stall × 5 bust days + never in each of the 24 cells), G2m (realised genuine net margin within ±1 point of target per category in the calibration-condition cells A|·|·|t40|ds0 and B|cash20|a0|ds0, pooled over the pilot seeds, or the floor binds). G6 confirmatory cells: Run A t40 ds 0 and ds 1, Run B ds 0 α 0. G4 (50%) is reported, not a gate.
  - **Noted, not a deviation.** In the smoke calibration, seconds stalls' margin before any fixed cost is negative in fish (−90%) and electronics (−54%) and 4% in designer, so their fixed cost floors at 0 (the plan: "report it and use 0").
- 2026-11-27 22:22, pilot (seeds 900–902; calibration 900–904; 4,384 s): **STOP.**
  - G2m fails: 6 of 15 genuine rows are outside ±1 point, by 1.2–1.7 points.
    - Cause, checked: seed spread, not the pipeline. The calibrated fixed cost applied to the calibration chains gives the targets exactly on 900–904, and exactly the pilot's realised margins on 900–902.
    - Per-seed honest margins span 0–4.2% (thin) and 17–40% (Run B designer).
  - G4b fails in A|thin|easy|t100|ds0 (exploratory): 11/54 genuine stalls exit before day 10 (20.4%), and all 54 by day 30. At t100 the t40-calibrated fixed cost gives honest margins of −26% to −29%.
  - Every confirmatory cell passes G4b (≤ 1.9%). G3 projects 5.25 h.
  - No pipeline fix exists, so the plan's STOP rule applies. Options are in `runs/pilot_aisles_r.md`.
- 2026-11-28, Randall: "Accept both, launch". Decided after the pilot and before any main-run chain.
  - **D7 (G2m accepted).** The ±1 point margin band fails on the 3-seed pilot subset because of seed-to-seed spread. The pilot reproduces the calibration chains exactly, so the calibration stands as computed on 900–904. The main-run reports give the realised honest net margins per cell, with their spread.
  - **D8 (G4b accepted).** G4b fails only in A|thin|easy|t100|ds0, an exploratory cell (20.4% of genuine stalls exit before day 10). The design is unchanged: t100 cells keep the t40 fixed cost (change 1). The t100 exits are reported as a result, and t100 gains are read with the caveat that the never benchmark may be a closing stall.
  - The driver `analysis/aisles_rerun_driver.sh` runs two blocks of at most 10 h, resuming from the cache, then the analysis.
- 2026-11-28 15:29: main run complete, analysis written (`runs/aisles_r_A.json`, `runs/aisles_r_B.json`). C2: PA1r, PA2r and PA3r supported; PB1r and PB2r not supported (both near 0, with narrow intervals). The plots (`analysis/aisles_rerun_plots.py`) are post hoc.
- 2026-11-28: C3, `runs/REPORT_2026-12b.md`. Plan closed. Pushed to origin; no tag made.
