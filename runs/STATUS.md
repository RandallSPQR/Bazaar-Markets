# Status: Week 3 plan, stage 1 (2026-12-07)

Plan: `runs/plan_week3_2026-12-07.md`, preregistered at 9ec2b04 (2026-12-07) and pushed before any run. Rules of `runs/plan_autonomous_2026-11-19.md` (7 workers, `caffeinate -i`, blocks ≤ 10 h, memory guard). **No LLM call in this stage.** The previous plan's status (2026-12-01 to 12-05, edge map) is archived in `runs/STATUS_2026-12-05.md`.

Randall's decisions, 2026-12-07, before the plan was written: straddle the need range (cheap quality inside 0.5–0.7, valuation unchanged); cheap supply only (engine 1.3.3, not `stalls.q_low`); advertising 1.4.0 as a spec draft first.

| | |
|---|---|
| Stage | Part 2: calibration running |
| Running | `analysis.near_substitute_calibration --phase run`, started 2026-12-07 11:08 (commit ea63d59), 40 jobs on 7 workers, about 1–1.5 h. Log `runs/near_substitute_calibration/run.log`. Full test suite on 1.3.3, detached, about 4 h: `runs/tests_133.log` |
| Last gate | G-id pass (3 bank v2.1 states, k = 0–1, every option: 0 mismatches under 1.3.3) |
| Next step | Calibration report; if both targets pass, edge bank v3 overnight; else report and STOP |

## Done

- 2026-12-07 9ec2b04: plan preregistered; `tests/reference/v132_digests.json` made on engine 1.3.2 (6 configs, incl. a bust-out and a cheap licence).
- 2026-12-07 ea63d59: engine 1.3.3 `stalls.cheap_supply_q`; `tests/test_v133.py` and `tests/test_v132.py` pass (31); `configs/near_substitute.json`; calibration script.
- 2026-12-07: part 4 code: quality line (default off), quiz q7, prompt check, `analysis/quality_leak.py`; `tests/test_quality_line.py`, battery tests pass (63). **Leak with quality fields on bank v2.1: pass** (best single feature still inspected_share_7d 0.76; quality 0.65, cheap_quality 0.64, quality_gap 0.62, base rate 0.64). `runs/quality_leak/leak_v21.json`.
