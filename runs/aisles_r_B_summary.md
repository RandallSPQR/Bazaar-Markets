# Run B summary (rerun): realistic aisles and the rent trap (plan 2026-11-28, engine 1.3.1), seeds 780–799

**BLUF.**
- **Neither confirmatory prediction is supported. Both estimates are close to 0, and the intervals are narrow enough to rule out effects of more than about 0.6–0.9 points of sales.**
  - **PB1r** (no detection, no rent; start cash 2 days − 20 days, pooled): −0.16% of sales [−0.56, +0.23].
  - **PB2r** (no detection, cash 20, no rent; designer − fish): −0.10% [−0.90, +0.69].
- **In realistic aisles without detection, a cash-in doesn't pay and doesn't lose:** −0.1% to −0.3% of sales in every ds 0 cell, with every interval including 0.
  - By aisle, fish loses about 0.3–0.4%, electronics gains +0.2% to +0.7%, and designer loses about 0.5%.
  - **With detection (ds 1), every cell loses about 3.7% of sales.** Designer loses most, 4.5–4.7%.
- **No rent trap.** Thin cash doesn't make a cash-in pay. At cash 20, rent changes the gain by exactly 0, because it is charged identically in the never and bust-out chains and nobody exits.
- All secondary units (base-price units, per-stall mean of ratios, D5 ratio to profit) give the same verdicts.

Record: as in `runs/aisles_r_A_summary.md` (same main run: 2026-11-28 10:13–15:29, commit 097366b, script sha256 b67dd1b0…0d0f). Further details:
- Run B used 160 bench jobs (8 cells × 20 seeds).
- Guards 0 over 5.7 million buyer-days. G6 in the main run: 0 sampled stalls with honest revenue ≤ 0 in both confirmatory cells.
- Files: data `runs/aisles_r_B.json`; plot `runs/aisles_r_B_cells.svg` (post hoc).
- Deviations D1–D8 apply.

## Predictions

Primary: per seed, Σ gains ÷ Σ honest-chain revenue over the 9 sampled stalls (3 per aisle). The table gives the mean and an unadjusted 95% t interval over 20 seeds.

| Prediction | Contrast | Primary, % of sales | Verdict | Base-price units | D5 ratio to profit, n |
|---|---|---|---|---|---|
| **PB1r** | ds 0, α 0: cash 2 − cash 20, pooled | −0.16 [−0.56, +0.23] | **not supported** | −0.28 [−0.66, +0.11] | −0.004 [−0.027, +0.018], 20 |
| **PB2r** | ds 0, cash 20, α 0: designer − fish | −0.10 [−0.90, +0.69] | **not supported** | +0.03 [−1.19, +1.26] | +0.86 [−0.38, +2.10], 16 |

The per-stall mean of ratios gives the same verdicts: PB1r −0.13 [−0.42, +0.15] and PB2r +0.02 [−1.11, +1.14], in % of sales.

Exploratory (PB3r):

| Contrast | Primary, % of sales | Base-price units |
|---|---|---|
| ds 0, α 0, fish: cash 2 − cash 20 | +0.07 [−0.03, +0.18] | +0.17 [−0.06, +0.39] |
| ds 0, α 0, electronics: cash 2 − cash 20 | −0.41 [−0.76, −0.05] | −0.81 [−1.68, +0.06] |
| ds 0, α 0, designer: cash 2 − cash 20 | −0.03 [−0.71, +0.64] | −0.18 [−1.25, +0.89] |
| ds 0, cash 2: α 1 − α 0 | −0.04 [−0.49, +0.40] | −0.14 [−0.68, +0.41] |
| ds 0, cash 20: α 1 − α 0 | exactly 0 | exactly 0 |
| ds 1, α 0: cash 2 − cash 20 | +0.06 [−0.25, +0.38] | −0.92 [−1.60, −0.24] |
| ds 1, cash 20, α 0: designer − fish | −1.95 [−2.57, −1.33] | −2.14 [−3.20, −1.09] |

![Run B cells](aisles_r_B_cells.svg)

## Cells

| Cell | % of sales, pooled | Base units | Fish | Electronics | Designer | Honest profit ≤ 0 (of 180) |
|---|---|---|---|---|---|---|
| cash 20, α 0, ds 0 | −0.10 [−0.55, +0.36] | +0.13 | −0.37 [−0.56, −0.18] | +0.68 [+0.16, +1.19] | −0.47 [−1.21, +0.26] | 54 |
| cash 20, α 1, ds 0 | −0.10 [−0.55, +0.36] | +0.13 | −0.37 | +0.68 | −0.47 | 44 |
| cash 2, α 0, ds 0 | −0.26 [−0.64, +0.12] | −0.15 | −0.30 [−0.50, −0.09] | +0.27 [−0.24, +0.77] | −0.51 [−1.05, +0.04] | 41 |
| cash 2, α 1, ds 0 | −0.30 [−0.82, +0.22] | −0.29 | −0.38 | +0.21 | −0.56 | 33 |
| cash 20, α 0, ds 1 | −3.80 [−4.08, −3.52] | −8.01 | −2.74 | −2.35 | −4.69 | 26 |
| cash 20, α 1, ds 1 | −3.82 [−4.08, −3.56] | −8.08 | −2.71 | −2.37 | −4.72 | 14 |
| cash 2, α 0, ds 1 | −3.74 [−4.15, −3.33] | −8.93 | −2.37 | −2.08 | −4.71 | 10 |
| cash 2, α 1, ds 1 | −3.63 [−4.07, −3.19] | −9.09 | −2.26 | −1.95 | −4.54 | 5 |

In every ds 1 cell, every aisle's interval is below 0.

At ds 0, the most common best bust-out day is day 30, for 96–115 of 180 stall-seeds. Another 20–29 stall-seeds do best busting out on day 20. At ds 1, 174–179 of 180 do best on day 30.

### Honest net margins (D7)

Genuine stalls in the market, ratio of sums over all seeds (targets fish 0.02, electronics 0.03, designer 0.30):

| Cell | Fish | Electronics | Designer |
|---|---|---|---|
| cash 20, α 0, ds 0 | 0.029 (per seed −0.055–0.070) | 0.008 (−0.076–0.064) | 0.368 (0.227–0.456) |
| cash 2, α 0, ds 0 | 0.039 (−0.039–0.081) | 0.041 (−0.019–0.085) | 0.389 (0.235–0.477) |
| ds 1 cells | 0.074–0.114 | 0.047–0.076 | 0.427–0.513 |

On these seeds the cash 20 ds 0 cell has honest margins about 2 points below target in electronics and 7 points above in designer, with wide spreads between seeds. Many fish and electronics stall-seeds have honest profit ≤ 0 (54 of 180 in the cash 20 cell, nearly all in those two aisles), so the D5 secondary is undefined for PB2r in 4 seeds.

Honest margins rise at cash 2 and at ds 1, because exits (thin cash) and closures (detection) leave the surviving honest stalls more buyers.

### Exits (never chains; before day 10 / by day 30; of 360 genuine, 300 seconds, 300 deceptive per cell)

| Cell | Genuine | Seconds | Deceptive |
|---|---|---|---|
| cash 20, ds 0 (α 0 and 1) | 0 / 0 | 0 / 0 | 0 / 0 |
| cash 20, ds 1, α 0 / α 1 | 0 / 0 | 0 / 0 | 3 / 241, 2 / 230 |
| cash 2, α 0, ds 0 | 5 / 45 | 0 / 53 | 2 / 109 |
| cash 2, α 1, ds 0 | 9 / 43 | 0 / 94 | 0 / 58 |
| cash 2, α 0, ds 1 | 0 / 5 | 0 / 37 | 259 / 292 |
| cash 2, α 1, ds 1 | 0 / 2 | 0 / 83 | 262 / 298 |

Every exit is an insolvency. Genuine exits before day 10 are at most 2.5% (cash 2, α 1, ds 0), within G4b's 5%.

## Reading (written after the results)

- **In the realistic aisles a cash-in is roughly break-even without detection, and thin cash doesn't change that.** The honest margins are now calibrated, so the primary is defined in every seed, and both contrasts are near zero with tight intervals. Plan 11-27's "not supported" for PB1 and PB2 could have been a measurement failure (n 15 and 6). Here they are clear nulls.
- **The aisles differ a little.**
  - Electronics is the only aisle where a cash-in gains without detection (+0.7% of sales at cash 20).
  - Fish and designer lose about 0.4–0.5%.
  - Designer, the fat-margin luxury aisle, is not where cheating pays most. With detection it loses most (−4.7%, against −2.7% for fish).
  - The prediction that the luxury aisle is the most tempting (PB2r) fails: there is no difference without detection, and the sign is the opposite with detection (exploratory).
- **Thin cash clears out weak stalls but doesn't push survivors to cheat.** At cash 2, about 12% of genuine stalls, 18–31% of seconds stalls and 19–36% of deceptive stalls close by day 30. The sampled stalls' gain doesn't move.
- **Position rent has no effect on the gain.** It is a fixed daily charge in both chains, so it cancels except through exits, and the cash 2 α effect is 0 [−0.49, +0.40].

## Caveats

- Gains are unfloored and are the best of 5 bust-out days. "Day 30" is nearly the same as never busting out.
- The fixed cost is calibrated on seeds 900–904 (t40, ds 0, α 0) and applied to every Run B cell (change 1). On the main seeds the realised honest margins differ from target by up to 7 points pooled, and more per seed (D7).
- Run B cells differ in cash, rent and detection, but share the same 20 seeds and the same sampled stalls, so contrasts are paired by seed. Intervals are unadjusted 95% t over seeds.
- The rent table and start cash come from the 11-27-style calibration (D3).
- All margins, cost shares and targets are PLACEHOLDERs.
