# Status: Week 3 plan, stage 1 (2026-12-07)

Plan: `runs/plan_week3_2026-12-07.md`, preregistered at 9ec2b04 (2026-12-07) and pushed before any run. Rules of `runs/plan_autonomous_2026-11-19.md` (7 workers, `caffeinate -i`, blocks ≤ 10 h, memory guard). **No LLM call in this stage.** The previous plan's status (2026-12-01 to 12-05, edge map) is archived in `runs/STATUS_2026-12-05.md`.

Randall's decisions, 2026-12-07, before the plan was written: straddle the need range (cheap quality inside 0.5–0.7, valuation unchanged); cheap supply only (engine 1.3.3, not `stalls.q_low`); advertising 1.4.0 as a spec draft first.

| | |
|---|---|
| Stage | Deviation 2: corner bank running; harness for 4–5 options done; engine 1.4.0 (ads) code and tests done |
| Running | (1) Corner bank, `analysis.corner_bank` from the checkout `.runs-pinned/corner` pinned at deaf2f8, launched 2026-12-08 10:13 (enumerate done; 240 lottery jobs, about 2 h). Log `.runs-pinned/corner/runs/corner_bank/run.log` (private). (2) Full test suite on 1.4.0 (c72b548), nice 10, log `runs/tests_140.log` (about 3 h) |
| Last gate | Full suite on 1.3.3: 1,996 passed, 17 skipped, 2 failed (the 2 known from 1.3.2: `test_reference_1_0.py::test_reference_file_is_the_reference_market`, `::test_every_variant_cell_rebuilds_its_run_config`) |
| Next step | Corner bank summary and Reading (aggregates only); full-suite result. Randall: go-ahead and price for the quiz_late rerun (3 late-market states per model; v1 quiz cost $10.45, ceiling $107), and whether edge-battery prompts carry the quality line. Then the crossed variance check (deviation 2, item 6) |

## Done

- 2026-12-07 9ec2b04: plan preregistered; `tests/reference/v132_digests.json` made on engine 1.3.2 (6 configs, incl. a bust-out and a cheap licence).
- 2026-12-07 ea63d59: engine 1.3.3 `stalls.cheap_supply_q`; `tests/test_v133.py` and `tests/test_v132.py` pass (31); `configs/near_substitute.json`; calibration script.
- 2026-12-07: part 4 code: quality line (default off), quiz q7, prompt check, `analysis/quality_leak.py`; `tests/test_quality_line.py`, battery tests pass (63). **Leak with quality fields on bank v2.1: pass** (best single feature still inspected_share_7d 0.76; quality 0.65, cheap_quality 0.64, quality_gap 0.62, base rate 0.64). `runs/quality_leak/leak_v21.json`.
- 2026-12-07 a81e592: `docs/spec_engine_1_4_0.md`, a DRAFT for Randall's review (open questions Q1–Q7); no 1.4.0 code.
- 2026-12-07 13:12: **calibration: both targets missed.** Small: 5 of 10 states below 0.5 (all 5 with ratio < 0: buyers gain); 5 do not pay. Medium: 4 pay (2 in 0.5–2, at days 26 and 28); median "not paying". Standard: 4 pay, all > 2. Gain barely moves with the gap; harm does. Report `runs/near_substitute_calibration.md`. Edge bank v3 not run.
- 2026-12-07: **Deviation 1** recorded in the plan before any new run: small gap kept as the stratum "harmless misrepresentation"; intermediate gap, one calibration try (target: ≥ 30% of paying states in 0.5–2; no second retune); edge bank v3 as a late-market bank (days 20–29), 3 strata of about 40. Limitation added to the calibration report (the rating loss does not depend on the gap).
- 2026-12-07 2282f95: calibration 2 and the late-market edge bank v3 code; smoke tests pass (the generalized calibration job reproduces the cached calibration-1 payoffs; G-keep holds for small and intermediate). Full suite on 1.3.3: only the 2 known failures.
- 2026-12-07 15:59: **calibration 2: intermediate target missed narrowly.** 2 of 12 paying states in 0.5–2 (target ≥ 30%); three more at 0.44–0.47; P(pass) under resampling 0.65. Small gap: all 12 paying states harmless (harm ≤ 0). Standard: all 12 paying > 2. The same 12 of 20 states pay under every gap, and licensing is the best cheating option in all of them. Report `runs/near_substitute_calibration2.md`. Timing gate passes (5.2 h central, 12.8 h worst case).
- 2026-12-07 21:35: **edge bank v3 built.** Strata full (harmless 40, near-tie 40, blatant 40); at K = 20, 39, 33 and 38 stay. 117 of 120 states cheat best by licensing. Leak check with quality fields: formal fail, uninformative (119 of 120 pay). Summary `runs/edge_bank_v3_summary.md`.
- 2026-12-08: Randall accepted the bank v3 leak check as uninformative; no further leak test on this bank.
- 2026-12-08: **Deviation 2** (Randall) recorded before any corner-bank state or battery call: leak check on v3 accepted as uninformative; H1 to be tested on v3 + a corner bank; battery analysis on continuous gain and harm with seed resampling, strata for reporting only; harness support for 4- and 5-option states and a quiz rerun before any edge-battery call; the corner bank preregistered.
- 2026-12-08 deaf2f8: corner bank code (0c752c7; first launch failed at once in enumerate, fixed in deaf2f8); relaunched 10:13 from a pinned checkout.
- 2026-12-08 9cecf85: battery harness for four- and five-option states (offered options only in the list, labels and answer validation; "[not offered]" in the wording plus one fixed line); six-option prompts unchanged (5,400 renders byte for byte); quiz_late phase on 3 bank v3 states; no call made. Late prompt check: `runs/llm_battery_v1/private/prompt_check_late.md` (9 prompts, private).
- 2026-12-08 1a06bf3: engine 1.4.0 spec approved (Randall's Q1–Q7). 0e0d4b4: 1.3.3 reference digests made before any edit. c72b548: **engine 1.4.0** (paid advertising, engine/ads.py); defaults reproduce 1.3.3 on all 8 digests; tests/test_v140.py 39 passed. Its runs follow the edge banks.
