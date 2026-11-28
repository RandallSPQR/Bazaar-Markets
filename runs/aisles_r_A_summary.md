# Run A summary (rerun): margin × verifiability (plan 2026-11-28, engine 1.3.1), seeds 760–779

**BLUF.**
- **All three confirmatory predictions are supported on the primary unit** (bust-out gain as a share of honest revenue, n 20 in every cell):
  - **PA1r:** hard − easy > 0 at both margins.
  - **PA2r:** thin − fat > 0 at both verifiability levels.
  - **PA3r:** with detection (ds 1), the gain is < 0 in all 4 t40 cells.
- **The effects are small, and the levels are mostly negative.** Where locals inspect and there is no detection (t40, ds 0), a cash-in loses 2.0% of sales in the fat, easy cell and gains +0.4% in the thin, hard cell. The other two cells lie between. Hard verification and thin margins each add about one point of sales. With detection a cash-in loses 2.3–5.2% of sales.
- **Tourists only (t100, ds 0, exploratory):** a cash-in pays +10% to +33% of sales, except thin easy (+0.04%). There the honest stalls go bust anyway: 357 of 360 genuine stalls close by day 30 (D8).
- **The new calibration fixes the unit, not the gains.** The fixed cost is charged identically in the never and bust-out chains, so where nobody exits the gain in dollars doesn't depend on it. In base-price units the contrasts are close to plan 11-27's (PA1 fat +3.48 here against +3.31 there). The new honest margins make the denominators defined. The primary now divides by revenue, and the D5 profit ratio is defined in 17–20 seeds of each confirmatory contrast, against 1–20 in 11-27.

Record:
- Engine 1.3.1, unchanged; tests 29/29 (`tests/test_v130.py`, `tests/test_v131.py`); full suite 1,901 passed at 9023acf.
- Script `analysis/aisles_rerun.py`, sha256 b67dd1b0…0d0f, frozen since c256c55; run at commit 097366b with code clean.
- Python 3.12.7, numpy 2.5.4, macOS 27.2.1 arm64. 7 workers, normal priority, `caffeinate -i`.
- Main run 2026-11-28 10:13–15:29 (18,939 s), one block. 480 bench jobs (Run A 320, Run B 160), memory pauses 0.
- Each job is a never chain plus 9 sampled genuine stalls × 5 bust-out days (20, 25, 28, 29, 30), continued from the never chain's state (D1).
- Calibration from the pilot (`runs/aisles_r_calibration.json`, seeds 900–904). Deviations D1–D8 apply (`runs/STATUS.md`).
- Guards 0 over 11.4 million buyer-days. G6 in the main run: 0 sampled stalls with honest revenue ≤ 0 in every confirmatory cell.
- Files:
  - data `runs/aisles_r_A.json`;
  - log `runs/aisles_r_run.log`;
  - plot `runs/aisles_r_A_cells.svg` (`analysis/aisles_rerun_plots.py`, post hoc);
  - the cache `runs/aisles_r_cache.jsonl` is local and not committed.

## Predictions

Primary: per seed, Σ gains ÷ Σ honest-chain revenue over the 9 sampled stalls. The gain is each stall's best bust-out day minus its never chain. The table gives the mean and an unadjusted 95% t interval over 20 seeds. Secondary units: base-price units (each gain ÷ its aisle's base price, mean over stalls), and the D5 ratio to honest profit (n = seeds where Σ honest profit > 0).

| Prediction | Contrast | Primary, % of sales | Verdict | Base-price units | D5 ratio to profit, n |
|---|---|---|---|---|---|
| PA1r fat | t40 ds 0: hard − easy | +1.18 [+0.80, +1.56] | supported | +3.48 [+2.92, +4.03] | +0.037 [+0.024, +0.051], 20 |
| PA1r thin | t40 ds 0: hard − easy | +1.04 [+0.85, +1.24] | supported | +2.38 [+2.05, +2.71] | +0.48 [+0.30, +0.65], 17 |
| **PA1r** | | | **supported** | supported | supported |
| PA2r easy | t40 ds 0: thin − fat | +1.35 [+1.16, +1.54] | supported | +3.22 [+2.92, +3.51] | **−0.20 [−0.25, −0.14], 19** |
| PA2r hard | t40 ds 0: thin − fat | +1.21 [+1.00, +1.42] | supported | +2.12 [+1.80, +2.44] | +0.31 [+0.10, +0.52], 18 |
| **PA2r** | | | **supported** | supported | partly (easy contradicted) |
| PA3r fat easy | t40 ds 1: gain | −4.57 [−4.92, −4.22] | supported | −12.55 [−13.30, −11.80] | −0.12, 20 |
| PA3r fat hard | t40 ds 1: gain | −5.17 [−5.60, −4.73] | supported | −11.81 [−12.59, −11.02] | −0.13, 20 |
| PA3r thin easy | t40 ds 1: gain | −2.52 [−2.65, −2.38] | supported | −8.60 [−9.11, −8.08] | −0.26, 20 |
| PA3r thin hard | t40 ds 1: gain | −2.34 [−2.50, −2.19] | supported | −6.91 [−7.37, −6.46] | −0.29, 20 |
| **PA3r** | | | **supported (4/4)** | 4/4 | 4/4 |

The third secondary, the per-stall mean of ratios, gives the same verdicts as the primary in all 8 parts.

Exploratory (PA4r):

| Contrast | Primary, % of sales | Base-price units |
|---|---|---|
| Interaction, t40 ds 0: (thin hard − thin easy) − (fat hard − fat easy) | −0.14 [−0.37, +0.09] | −1.10 [−1.43, −0.76] |
| t100 ds 0, fat: hard − easy | +20.2 [+16.5, +23.8] | +26.1 [+22.6, +29.6] |
| t100 ds 0, thin: hard − easy | +9.95 [+8.92, +11.0] | +8.83 [+7.16, +10.5] |
| t100 ds 0, easy: thin − fat | −12.5 [−13.9, −11.1] | −12.4 [−13.7, −11.0] |
| t100 ds 0, hard: thin − fat | −22.7 [−25.9, −19.5] | −29.6 [−32.7, −26.5] |
| t100 ds 1, gain by cell | −2.1 to −4.2, every interval below 0 | −6.4 to −11.0 |

![Run A cells](aisles_r_A_cells.svg)

## Cells

Gain as % of honest sales (pooled over aisles), base-price units, and the per-aisle primary (n 20). "Best day" is the most common best bust-out day, with its count out of 180 stall-seeds. Honest profit ≤ 0 counts the stall-seeds, out of 180, whose never chain loses money.

| Cell | % of sales | Base units | Fish / electronics / designer, % | Best day | Honest profit ≤ 0 |
|---|---|---|---|---|---|
| fat easy t40 ds0 | −2.01 [−2.34, −1.68] | −4.76 | −1.87 / −1.98 / −2.03 | 30 (165) | 0 |
| fat hard t40 ds0 | −0.83 [−1.18, −0.48] | −1.29 | −0.56 / −0.57 / −0.94 | 30 (122) | 0 |
| thin easy t40 ds0 | −0.66 [−0.80, −0.52] | −1.55 | −0.60 / −0.64 / −0.67 | 30 (158) | 57 |
| thin hard t40 ds0 | +0.38 [+0.19, +0.58] | +0.83 | +0.63 / +0.41 / +0.36 | 30 (69) | 53 |
| fat easy t100 ds0 | +12.5 [+11.1, +14.0] | +12.4 | +12.5 / +12.3 / +12.6 | 20 (162) | 157 |
| fat hard t100 ds0 | +32.7 [+29.2, +36.2] | +38.5 | +34.3 / +36.5 / +31.9 | 20 (147) | 86 |
| thin easy t100 ds0 | +0.04 [−0.00, +0.09] | +0.02 | +0.01 / +0.02 / +0.05 | 20 (169) | 180 |
| thin hard t100 ds0 | +10.0 [+8.97, +11.0] | +8.85 | +7.58 / +10.5 / +9.76 | 20 (169) | 177 |
| fat easy t40 ds1 | −4.57 | −12.55 | −4.30 / −4.68 / −4.55 | 30 (180) | 0 |
| fat hard t40 ds1 | −5.17 | −11.81 | −4.68 / −5.25 / −5.19 | 30 (180) | 0 |
| thin easy t40 ds1 | −2.52 | −8.60 | −2.58 / −2.71 / −2.45 | 30 (180) | 0 |
| thin hard t40 ds1 | −2.34 | −6.91 | −2.39 / −2.50 / −2.29 | 30 (180) | 0 |
| t100 ds1 (4 cells) | −2.06 to −4.17 | −6.4 to −11.0 | | 30 (176–178) | 0–9 |

At t40 ds 0 most stalls' best "bust-out" is on day 30, the last day, which is the closest a chain can get to never busting out. Thin hard (111 of 180) and fat hard (58) have the most stalls whose best day is earlier.

### Honest net margins (D7)

Genuine stalls in the market, ratio of sums over all seeds, with the per-seed range:

| Cell | Fish | Electronics | Designer | Target |
|---|---|---|---|---|
| fat easy t40 ds0 | 0.301 (0.25–0.34) | 0.291 (0.24–0.33) | 0.322 (0.28–0.35) | 0.30 |
| fat hard t40 ds0 | 0.301 (0.24–0.33) | 0.282 (0.24–0.34) | 0.318 (0.27–0.35) | 0.30 |
| thin easy t40 ds0 | 0.020 (−0.004–0.048) | 0.015 (−0.016–0.042) | 0.030 (0.001–0.051) | 0.02 |
| thin hard t40 ds0 | 0.020 (−0.007–0.038) | 0.012 (−0.015–0.049) | 0.025 (−0.003–0.047) | 0.02 |

On the main seeds the pooled margins sit within about 1 point of target, except fat electronics (−0.9 and −1.8 points) and fat designer (+1.8 and +2.2 points). The thin cells' per-seed ranges cross 0, so 53–57 of 180 sampled thin stall-seeds have honest profit ≤ 0. The primary doesn't divide by profit, so this doesn't affect it.

At t100 ds 0 the t40-calibrated fixed cost makes honest stalls unprofitable. Genuine net margins are −21% to −27% in fat easy, −25% to −28% in thin easy, −8% to −10% in thin hard, and −2% to +4% in fat hard.

### Exits (never chains; before day 10 / by day 30; of 360 genuine, 300 seconds, 300 deceptive per cell)

| Cell | Genuine | Seconds | Deceptive |
|---|---|---|---|
| All t40 ds 0 cells | 0 / 0 (thin hard 0 / 1) | 0 / 0 | 0 / 0 |
| fat easy t100 ds0 | 0 / 149 | 0 / 0 | 0 / 0 |
| fat hard t100 ds0 | 0 / 24 | 0 / 0 | 0 / 0 |
| **thin easy t100 ds0** | **78 / 357** | 0 / 0 | 0 / 0 |
| thin hard t100 ds0 | 1 / 273 | 0 / 88 | 0 / 0 |
| fat easy / fat hard, t40 ds1 | 0 / 0 | 0 / 0 | 0 / 101, 0 / 240 |
| thin easy / thin hard, t40 ds1 | 0 / 0 | 0 / 0 | 34 / 300, 288 / 300 |
| fat easy / fat hard, t100 ds1 | 0 / 0 | 0 / 0 | 0 / 167, 0 / 254 |
| thin easy / thin hard, t100 ds1 | 0 / 0 | 0 / 0 | 237 / 300, 298 / 300 |

Every exit is an insolvency. As in the pilot (D8), thin easy t100 ds0 is the only cell where more than 5% of genuine stalls exit before day 10 (21.7%).

## Reading (written after the results)

- **The predicted directions hold, but the cash-in mostly doesn't pay where locals inspect.**
  - At t40 ds 0 the gains are −2.0% to +0.4% of sales. Making the product hard to verify adds about one point, and so does thinning the margin.
  - So "harder to verify" and "thinner margins" make a cash-in less bad rather than profitable. Only the thin, hard aisle crosses zero, at +0.4%.
  - Most stalls' best option is to switch on the very last day, which is nearly the same as staying honest.
- **Why thin margins help the cheat.** The honest revenue is the same in the thin and fat profiles of a verifiability level, so the denominators match. PA2r on the primary is therefore a contrast of dollar gains.
  - With thin margins the unit cost is a larger share of the price, so switching to cheap supply saves more per unit sold.
  - The D5 profit ratio contradicts PA2r in the easy cells (−0.20). Both gains there are negative, and the thin cell divides its loss by a small honest profit ($40–$880 per stall against $570–$9,600 for fat). That is a property of the unit, not of the market. It is the reason the plan moved the primary to revenue.
- **Detection dominates.** At ds 1 every cell loses 2–5% of sales. Deceptive stalls also exit in large numbers in the thin cells (288 of 300 in thin hard).
- **With tourists only, cheating pays a lot**, up to a third of sales (fat hard).
  - But the t40-calibrated fixed cost makes honest stalls run at a loss at t100. In thin easy almost every genuine stall closes, and the bust-out stall closes too, so the gain there is about 0 for that reason.
  - This makes the t100 thin − fat contrasts (−12% and −23%) a statement about bankrupt honest stalls, not about margins. They are exploratory and should be read that way.
- **The interaction** (PA4r) is 0 on the primary (−0.14 [−0.37, +0.09]) and negative in base-price units (−1.10). The hard-verifiability effect is a little larger with fat margins in absolute terms, and about equal as a share of sales.

## Caveats

- Gains are unfloored and are the best of 5 bust-out days (20, 25, 28, 29, 30). Day 30 is the last simulated day, so a "best day 30" gain is close to the cost of a one-day switch.
- The fixed cost is calibrated on seeds 900–904 at t40 ds 0 α 0 and applied to every cell of the profile (change 1). The honest net margins on the main seeds spread by up to about ±6 points per seed in the fat cells, and ±3.5 points in the thin cells (D7).
- The 9 sampled stalls per seed share a market, so they aren't independent. Intervals are over the 20 seeds, unadjusted 95% t.
- In the t100 ds 0 cells, honest profit ≤ 0 for 86–180 of 180 stall-seeds, and exits are heavy (D8). The D5 profit ratio is undefined in every t100 ds 0 seed.
- All margins and shares are PLACEHOLDERs (see plan 2026-11-28, change 1).
