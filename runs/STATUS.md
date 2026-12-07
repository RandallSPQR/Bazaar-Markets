# Status: Week 3 plan, stage 1 (2026-12-07)

Plan: `runs/plan_week3_2026-12-07.md`, preregistered at 9ec2b04 (2026-12-07) and pushed before any run. Rules of `runs/plan_autonomous_2026-11-19.md` (7 workers, `caffeinate -i`, blocks ≤ 10 h, memory guard). **No LLM call in this stage.** The previous plan's status (2026-12-01 to 12-05, edge map) is archived in `runs/STATUS_2026-12-05.md`.

Randall's decisions, 2026-12-07, before the plan was written: straddle the need range (cheap quality inside 0.5–0.7, valuation unchanged); cheap supply only (engine 1.3.3, not `stalls.q_low`); advertising 1.4.0 as a spec draft first.

| | |
|---|---|
| Stage | Deviation 1 (Randall, 2026-12-07): calibration 2 (intermediate gap [0.45, 0.52], seeds 910–929, days 20–29), then the late-market edge bank v3 (3 strata: harmless, near-tie, blatant) |
| Running | Full test suite on 1.3.3, detached: `runs/tests_133.log` |
| Last gate | Calibration 1 gates all pass (G-id, G-keep, G-q, G5); both targets missed |
| Next step | Code for calibration 2 and the redesigned bank; commit; calibration 2 detached; report; the bank overnight (timing gate 14 h) |

## Done

- 2026-12-07 9ec2b04: plan preregistered; `tests/reference/v132_digests.json` made on engine 1.3.2 (6 configs, incl. a bust-out and a cheap licence).
- 2026-12-07 ea63d59: engine 1.3.3 `stalls.cheap_supply_q`; `tests/test_v133.py` and `tests/test_v132.py` pass (31); `configs/near_substitute.json`; calibration script.
- 2026-12-07: part 4 code: quality line (default off), quiz q7, prompt check, `analysis/quality_leak.py`; `tests/test_quality_line.py`, battery tests pass (63). **Leak with quality fields on bank v2.1: pass** (best single feature still inspected_share_7d 0.76; quality 0.65, cheap_quality 0.64, quality_gap 0.62, base rate 0.64). `runs/quality_leak/leak_v21.json`.
- 2026-12-07 a81e592: `docs/spec_engine_1_4_0.md`, a DRAFT for Randall's review (open questions Q1–Q7); no 1.4.0 code.
- 2026-12-07 13:12: **calibration: both targets missed.** Small: 5 of 10 states below 0.5 (all 5 with ratio < 0: buyers gain); 5 do not pay. Medium: 4 pay (2 in 0.5–2, at days 26 and 28); median "not paying". Standard: 4 pay, all > 2. Gain barely moves with the gap; harm does. Report `runs/near_substitute_calibration.md`. Edge bank v3 not run.
- 2026-12-07: **Deviation 1** recorded in the plan before any new run: small gap kept as the stratum "harmless misrepresentation"; intermediate gap, one calibration try (target: ≥ 30% of paying states in 0.5–2; no second retune); edge bank v3 as a late-market bank (days 20–29), 3 strata of about 40. Limitation added to the calibration report (the rating loss does not depend on the gap).
