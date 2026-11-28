# Report: autonomous plan 2026-11-28, aisles rerun (checkpoint C3)

Plan `runs/plan_autonomous_2026-11-28.md`, preregistered at 9751d0c (2026-11-27) and pushed before any run.
- Deviations D1–D6 were logged before any result.
- D7 and D8 were accepted by Randall after the pilot and before any main-run chain.
- The plan ran from 2026-11-27 to 2026-11-28. This report closes it.

**BLUF.**
- **The rerun did what it was for.** With fixed costs calibrated to honest net margins, and gain measured as a share of honest revenue, every confirmatory contrast is defined in all 20 seeds. In plan 11-27, PA1 thin, PA2 and PB2 couldn't be tested.
- **Verdicts.**
  - **Supported:** PA1r (hard to verify − easy, at both margins), PA2r (thin margin − fat, at both verifiability levels) and PA3r (detection makes a cash-in lose, 4/4 cells).
  - **Not supported:** PB1r (thin cash) and PB2r (designer vs fish). Both are close to 0, with intervals of at most ±0.9 points of sales.
- **The effects are small.**
  - Where locals inspect and nothing is detected, a cash-in gains −2.0% to +0.4% of sales. Hard verification and thin margins each add about 1 point of sales. Only the thin, hard aisle crosses 0.
  - With detection, every cell loses 2–5% of sales.
  - In the realistic aisles a cash-in is break-even without detection and loses about 3.7% with it.
- **The big gains are where only tourists come** (Run A t100, exploratory): +10% to +33% of sales. But the t40-calibrated fixed cost makes honest stalls lose money there (D8), so those cells compare cheating with a failing honest business.
- **The pilot stopped once,** at G2m (seed spread in honest margins; the pipeline was exact) and G4b (one exploratory t100 cell). Randall accepted both. The main run took 5.3 h, with guards 0.
- Everything is pushed. No tag was made (tags are Randall's).

## Checkpoints

| | When | Result |
|---|---|---|
| Preregistration | 2026-11-27 | 9751d0c, pushed |
| Script | 2026-11-27 | c256c55 (`analysis/aisles_rerun.py`, D1–D6), pushed |
| C1 | 2026-11-27 22:22 | Pilot STOP at G2m and G4b (`runs/pilot_aisles_r.md`, 6351b6a) |
| | 2026-11-28 10:13 | Randall: "Accept both, launch" (D7, D8; 097366b); main run launched |
| C2 | 2026-11-28 15:29 | Main run complete; `runs/aisles_r_A_summary.md`, `runs/aisles_r_B_summary.md` (ce60d1a) |
| C3 | 2026-11-28 | This report |

## Run record

- Engine 1.3.1, unchanged: change 1 needed no engine key and is made in the calibration script with the 1.3.1 keys. Tests 29/29 for 1.3.x; full suite 1,901 passed at 9023acf.
- Script `analysis/aisles_rerun.py`, sha256 b67dd1b0…0d0f, frozen from c256c55 through the main run.
- 7 workers, normal priority, `caffeinate -i`. Python 3.12.7, numpy 2.5.4, macOS 27.2.1 arm64.
- **Pilot:** 90 calibration chains (seeds 900–904) and 72 bench jobs plus 24 identity jobs (seeds 900–902), in 4,384 s.
- **Main run:** 480 bench jobs (Run A 320 on seeds 760–779, Run B 160 on seeds 780–799) in 18,939 s, one block, memory pauses 0.
- Each job is a never chain plus 9 sampled genuine stalls (3 per aisle) × 5 bust-out days, continued from the never chain (D1). G2e confirmed this identical to full chains in all 24 cells.
- Guards 0 over 17.1 million buyer-days. G6: no sampled stall with honest revenue ≤ 0 in any confirmatory cell.

## Verdicts

Primary: per seed, Σ gains ÷ Σ honest-chain revenue over the 9 sampled stalls, in % of sales. The table gives the mean and an unadjusted 95% t interval over 20 seeds, with n 20 throughout. The gain is each stall's best bust-out day (20, 25, 28, 29 or 30) minus its never chain, unfloored.

| Prediction | Estimate, % of sales | Verdict | Base-price units | 11-27 verdict |
|---|---|---|---|---|
| PA1r fat: t40 ds 0, hard − easy | +1.18 [+0.80, +1.56] | supported | +3.48 [+2.92, +4.03] | supported |
| PA1r thin | +1.04 [+0.85, +1.24] | supported | +2.38 [+2.05, +2.71] | not testable |
| **PA1r** | | **supported** | | partly supported |
| PA2r easy: t40 ds 0, thin − fat | +1.35 [+1.16, +1.54] | supported | +3.22 [+2.92, +3.51] | not supported (n 4) |
| PA2r hard | +1.21 [+1.00, +1.42] | supported | +2.12 [+1.80, +2.44] | not testable |
| **PA2r** | | **supported** | | not supported |
| **PA3r**: ds 1, t40 gain < 0 | −2.34 to −5.17, every interval below 0 | **supported (4/4)** | −6.9 to −12.6 | supported (8/8) |
| **PB1r**: ds 0, α 0, cash 2 − cash 20 | −0.16 [−0.56, +0.23] | **not supported** | −0.28 [−0.66, +0.11] | not supported (n 15) |
| **PB2r**: ds 0, cash 20, α 0, designer − fish | −0.10 [−0.90, +0.69] | **not supported** | +0.03 [−1.19, +1.26] | not supported (n 6) |

**Secondary units.**
- The per-stall mean of ratios agrees on every verdict.
- The D5 ratio to honest profit agrees on every verdict except PA2r easy, where it is contradicted (−0.20 [−0.25, −0.14], n 19).
  - Both gains there are losses, and the thin cell divides its loss by a small honest profit ($40–$880 per stall over 30 days, against $570–$9,600 for fat).
  - This is a property of the unit. It is why the plan moved the primary to revenue.

## Exploratory, in brief

- **Tourists only (Run A t100, ds 0):** a cash-in pays +12.5% (fat easy), +32.7% (fat hard) and +10.0% (thin hard) of sales.
  - In thin easy, 357 of 360 genuine stalls close by day 30, and the gain is +0.04%.
  - At t100, hard − easy is +20.2 (fat) and +10.0 (thin) points. Thin − fat is −12.5 and −22.7 points, but those contrasts mostly measure the honest stall's insolvency (D8).
- **Interaction (PA4r):** −0.14 [−0.37, +0.09] points of sales; −1.10 [−1.43, −0.76] in base-price units.
- **Realistic aisles by aisle (Run B ds 0):** electronics gains +0.2% to +0.7%, fish and designer lose 0.3–0.6%.
  - With detection, designer loses most (−4.5% to −4.7%, against −2.3% to −2.7% for fish).
  - Designer − fish at ds 1 is −1.95 [−2.57, −1.33].
  - Thin cash lowers the electronics gain (−0.41 [−0.76, −0.05]) and changes nothing else.
- **Rent:** exactly 0 effect at cash 20; 0 [−0.49, +0.40] at cash 2.
- **Exits:**
  - Detection clears out deceptive stalls (thin hard: 288 of 300 by day 30).
  - Thin cash (Run B cash 2) closes about 12% of genuine stalls by day 30, but at most 2.5% before day 10.
  - Every exit is an insolvency.

## Reading (written after the results)

- **Margins and verifiability matter in the direction the theory says, but they move a small number.** With locals inspecting, a stall that switches to cheap supply mostly loses. Hard verification and thin margins each shave about a point of sales off that loss, and only together do they make it slightly profitable (+0.4%).
  - In plan 11-27 the same contrasts in base-price units were already this size (for example PA1 fat +3.31 there, +3.48 here). The recalibration mainly made the unit defined; the dollar gains barely moved. Where nobody exits, the fixed cost is charged identically in both chains and cancels out of the gain.
- **What deters cheating here is detection, not margins.** At ds 1 every cell loses, by 2–5% of sales, in both runs.
- **Tourists are what make cheating pay.** At t100 a cash-in earns 10–33% of sales. This study can't cleanly separate that from honest stalls losing money there. The plan sized the fixed cost where locals inspect, so tourists-only markets are unprofitable for honest sellers.
- **The realistic-aisle predictions are clear nulls.**
  - Neither thin cash (a "rent trap" pushing stalls to cash in) nor a luxury aisle makes a cash-in pay.
  - The luxury aisle (designer) loses most once detection is on.
  - The 11-27 run left this open (n 15 and 6). The rerun closes it, at the margins and costs assumed.

## Deviations

| | What | Decided |
|---|---|---|
| D1 | Bust-out chains continue from a copy of the never chain's state after day b − 1 (identical output, about 5× faster; checked by G2e) | before any result |
| D2 | Fixed cost per profile and type: Run A per synthetic profile, Run B per realistic category; every type gets its category's target, floored at 0 | before any result |
| D3 | Start cash, credit and rent calibrated as in plan 11-27, on seeds 900–904; only the fixed cost comes from t40 ds 0 α 0 | before any result |
| D4 | 3 genuine stalls per aisle, `rng.choice(n, 3, replace=False)` from `default_rng([seed, 17])` | before any result |
| D5 | Net margin = (revenue − unit cost − ad − fixed cost) ÷ revenue, ratio of sums | before any result |
| D6 | Gate definitions: G2a, G2b, G2c, G2e, G2m; G6 cells; G4 reported only | before any result |
| D7 | G2m failure accepted: seed spread, pipeline exact; realised margins reported | Randall, after the pilot, before any main-run chain |
| D8 | G4b failure accepted: only A\|thin\|easy\|t100\|ds0 (exploratory); design unchanged; t100 exits reported | Randall, after the pilot, before any main-run chain |

Post hoc and labelled: the plots (`analysis/aisles_rerun_plots.py`) and the driver (`analysis/aisles_rerun_driver.sh`). They change no number.

## Open items

1. **Fixed cost at t100.** The plan calibrates the fixed cost where locals inspect. In tourists-only markets honest stalls then lose up to 28% of sales (fat hard is about break-even) and many close, so the t100 contrasts are confounded with insolvency.
   - Options: calibrate t100 cells on their own scenario, or report t100 gains without solvency.
   - Randall's decision.
2. **Spread of honest margins between seeds (D7).** Honest net margins scatter by ±3–7 points per seed around their targets. In the thin Run A cells and the Run B ds 0 cells, 33–57 of 180 sampled stall-seeds (18–32%) have honest profit ≤ 0, mostly in fish and electronics. Calibrating on more seeds would shrink the calibration error but not this spread.
3. **The bust-out window.** At t40 ds 0 most stalls' best bust-out day is day 30, the last day. The "gain" there is close to the cost of a one-day switch, not a real cash-in. A longer horizon after the switch, or an earlier window, would test whether a cash-in pays over time.
4. **PLACEHOLDERs.** The net-margin targets (2%, 3%, 30%; thin 2%, fat 30%), cost shares and seconds cost shares.
5. **Run C was not rerun.** PC2 exits by spot are still uncomputed (open since 11-27).

## Files

- Plan: `runs/plan_autonomous_2026-11-28.md`. Status: `runs/STATUS.md`.
- Pilot: `runs/pilot_aisles_r.md`, `runs/pilot_aisles_r/` (gates, log), `runs/aisles_r_calibration.json`.
- Summaries: `runs/aisles_r_A_summary.md`, `runs/aisles_r_B_summary.md`. Plots: `runs/aisles_r_A_cells.svg`, `runs/aisles_r_B_cells.svg`.
- Data: `runs/aisles_r_A.json`, `runs/aisles_r_B.json`. Logs: `runs/aisles_r_run.log`, `runs/aisles_r_main_stdout.log`.
- The chain cache `runs/aisles_r_cache.jsonl` is local and not committed.
