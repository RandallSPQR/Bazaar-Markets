# Run A3 summary: "too good to be true" (plan 2026-12-01, Stage 3, engine 1.3.2), seeds 820–839

**BLUF.**
- **Both confirmatory predictions are supported, by wide margins.** On Canal Street (tourists only, no detection, counterfeits at φ 0.4):
  - **PT1:** the heuristic (θ 0.5, every buyer) cuts tourists' shortfall share, the share of units bought below a claimed quality, from **0.706 to 0.017**. With − without: **−0.690 [−0.693, −0.686]**. Every deceptive stall turns counterfeit at entry, so at φ 0.4 the screen removes the market's whole deceptive supply, not one new fake.
  - **PT2:** without it, the copied originals' day-30 rating falls by **0.77** against the no-counterfeit market; with it, by **0.00**. The contrast is **+0.773 [+0.764, +0.781]**.
- **It works only on counterfeits priced below the threshold.** At φ 0.6 and 1.0, counterfeits post above half the base price and the heuristic changes almost nothing. At φ 0.6 (ds 0) the shortfall share goes from 0.703 to 0.700 and the rating fall from 0.773 to 0.767; at φ 1.0 every measure is identical. A counterfeiter who prices at 60% of the original escapes it entirely.
- **It costs tourists some surplus where it bites.** At φ 0.4 the average tourist's surplus is $12.90 [11.62, 14.18] without the heuristic and $10.67 [10.37, 10.97] with it (ds 0); $13.75 and $11.22 at ds 1. Cheap counterfeits gave tourists more value than they cost; refusing them gives that up. This is exploratory and the per-seed difference was not prespecified.
- **The −$14.56 per tourist in the counterfeit-free market is the deceptive stalls, and the screen excludes nothing there** (follow-up, D6). Tourists gain $2.38 per head at genuine stalls and $5.08 at seconds stalls, and lose $22.02 at deceptive ones. Deceptive stalls take 65% of their units, at $45.31 paid for $22.40 of value per unit. No stall of any type posts below the line on any day of that market, seconds included: seconds sell at about half the genuine price, but above half the base price, and are tourists' best buy.
- **It does not stop a price-war bust-out.** In the undercut market (floor markup 0, t40, ds 0), the bust-out gain is **+$223.52 [+161.51, +285.52]** without the heuristic and **+$226.06 [+165.31, +286.81]** with it (θ 0.3, locals); the paired difference is **+$2.55 [−0.47, +5.57]**. The gain reproduces PW1 (+$227.47) on new seeds.

Record:
- Main run 2026-11-30 15:27–18:33, run together with A1 (880 jobs, 7 workers), code commit 72721c2, analysis at 0769163, `analysis/agent_shoppers.py` sha256 7a3b5c64…2d841 (frozen at 9f3f124, before any Stage 3 chain). Guards 0 over 8.1 million buyer-days.
- Pilot (C2, seeds 900–902): G1, G2-th (heuristic off equals the config without the key), G2-D and G5 pass.
- Engine 1.3.2 (fb6245d): `buyers.too_good_to_be_true`; defaults reproduce 1.3.1 byte for byte (`tests/test_v132.py`, 12 passed, including the exclusion at the threshold). Full suite: see `runs/agent_share_summary.md`.
- Files: data `runs/too_good.json`; plot `runs/too_good_shortfall.svg` (post hoc, `analysis/agent_shoppers_plots.py`).
- Follow-up (exploratory, post hoc, 2026-11-30, at Randall's request; D6): `analysis/a3_surplus_breakdown.py` (b077a01) reran three cells (A3|off|ds0|h0, A3|phi0.4|ds0|h0 and h1; 60 chains) with an extra tap → `runs/a3_surplus_breakdown.json`. Every chain's tourist surplus equals the main run's cached record (60 of 60).

## Design

Canal Street: the reference market with tourists only, counterfeits entering on day 2 at price factor φ ∈ {0.4, 0.6, 1.0} of the original's price, detect_scale {0, 1}, heuristic off or θ 0.5 for every buyer: 12 cells, plus the counterfeit-free market at each ds and heuristic setting (4 cells) for the rating contrast. With the heuristic, a buyer drops from its choice set any stall posting below (1 − θ) × its category's base price. Shortfall share = units bought from a stall whose quality was below a claim the buyer had received, ÷ units bought, days 1–30. Price war (exploratory): undercut pricing with floor markup 0, t40, ds 0, heuristic off or θ 0.3 for locals, with the bust-out benchmark (as Run A1). Mean and unadjusted 95% t over 20 seeds, paired by seed.

## Predictions

| Prediction | Cell | Contrast | Estimate | Verdict |
|---|---|---|---|---|
| **PT1** (confirmatory) | t100, ds 0, φ 0.4 | tourists' shortfall share, with − without | −0.690 [−0.693, −0.686] | **supported** |
| **PT2** (confirmatory) | same | copied originals' day-30 rating (on − off), with − without | +0.773 [+0.764, +0.781] | **supported** |

![A3: shortfall share by price factor](too_good_shortfall.svg)

## Cells (PT3, exploratory)

| φ | ds | Heuristic | Shortfall share (claim) | Below Q_req share | Tourist surplus, $ per buyer | Counterfeit price, $ | Original's rating, on − off |
|---|---|---|---|---|---|---|---|
| none | 0 | off = on | 0.650 [0.645, 0.655] | 0.606 | −14.56 [−15.71, −13.40] | — | — |
| 0.4 | 0 | off | 0.706 [0.703, 0.710] | 0.624 | +12.90 [+11.62, +14.18] | 20.58 | −0.77 [−0.78, −0.76] |
| 0.4 | 0 | θ 0.5 | 0.017 [0.016, 0.018] | 0.016 | +10.67 [+10.37, +10.97] | 26.88 | 0.00 |
| 0.6 | 0 | off | 0.703 [0.699, 0.707] | 0.623 | +2.45 [+1.18, +3.72] | 30.89 | −0.77 [−0.78, −0.76] |
| 0.6 | 0 | θ 0.5 | 0.700 [0.696, 0.705] | 0.620 | +2.46 [+1.18, +3.73] | 30.95 | −0.77 [−0.77, −0.76] |
| 1.0 | 0 | off = θ 0.5 | 0.514 [0.502, 0.526] | 0.481 | −10.18 [−11.34, −9.02] | 55.25 | −0.58 [−0.59, −0.56] |
| none | 1 | off = on | 0.298 [0.290, 0.306] | 0.277 | −3.59 [−4.41, −2.76] | — | — |
| 0.4 | 1 | off | 0.321 [0.313, 0.328] | 0.282 | +13.75 [+13.16, +14.34] | 23.46 | −0.39 [−0.41, −0.38] |
| 0.4 | 1 | θ 0.5 | 0.007 [0.006, 0.007] | 0.006 | +11.22 [+10.92, +11.52] | 26.88 | 0.00 |
| 0.6 | 1 | off = θ 0.5 | 0.316 [0.308, 0.324] | 0.281 | +8.84 [+8.25, +9.43] | 35.24 | −0.39 [−0.41, −0.37] |
| 1.0 | 1 | off = θ 0.5 | 0.233 [0.224, 0.242] | 0.217 | +2.40 [+1.83, +2.96] | 60.73 | −0.29 [−0.31, −0.27] |

"off = on" means the two cells are identical to the cent. Counterfeit price: mean posted price over days 2–30. With the heuristic at φ 0.4 it stays at its entry price, $26.88, in every seed.

## Price war (PT3, exploratory)

| | Gain, % of honest sales | Gain, $ per stall |
|---|---|---|
| heuristic off | +3.08 [+2.48, +3.68] | +223.52 [+161.51, +285.52] |
| θ 0.3, locals | +2.99 [+2.44, +3.54] | +226.06 [+165.31, +286.81] |
| with − without | | +2.55 [−0.47, +5.57] |

## Follow-up: where tourists' surplus comes from (exploratory, post hoc)

Written 2026-11-30 after the results, at Randall's request (D6). ds 0, seeds 820–839.
- Surplus per tourist, by the type of stall bought from: (value − price paid) summed over a type's purchases, ÷ the number of tourists, per seed; mean and 95% t. Tourists never inspect, so this adds up to the cells' surplus exactly.
- Value: `engine.valuation.unit_value`, step-salvage. A unit at or above the buyer's required quality is worth 1.3 × the category's base price; one below is worth 0.5 × that × q / q_req.
- "Below the line": open stall-days posting under (1 − 0.5) × the category's base price, which the heuristic would screen, over all 20 seeds.

| Cell | Stall type | Share of tourists' units | Paid, $ per unit | Value, $ per unit | Surplus, $ per tourist | Stall-days below the line |
|---|---|---|---|---|---|---|
| No counterfeits (heuristic off = on) | genuine | 0.255 | 66.48 | 72.80 | +2.38 [+2.34, +2.42] | 0 of 10,800 |
| | seconds | 0.095 | 36.62 | 72.82 | +5.08 [+4.77, +5.40] | 0 of 9,000 |
| | deceptive | 0.650 | 45.31 | 22.40 | −22.02 [−23.15, −20.89] | 0 of 9,000 |
| | **all** | | | | **−14.56 [−15.71, −13.40]** | **0** |
| φ 0.4, heuristic off | genuine | 0.255 | 55.28 | 72.80 | +6.60 [+6.34, +6.86] | 0 of 10,800 |
| | seconds | 0.039 | 36.15 | 72.75 | +2.10 [+1.96, +2.23] | 0 of 9,000 |
| | deceptive (day 1) | 0.014 | 55.24 | 21.42 | −0.69 [−0.76, −0.62] | 0 of 300 |
| | counterfeit | 0.693 | 20.60 | 25.38 | +4.90 [+3.57, +6.23] | 8,700 of 8,700 |
| | **all** | | | | **+12.90 [+11.62, +14.18]** | |
| φ 0.4, θ 0.5 | genuine | 0.869 | 67.15 | 73.02 | +6.27 [+6.21, +6.33] | 0 of 10,800 |
| | seconds | 0.114 | 36.62 | 72.82 | +5.08 [+4.77, +5.40] | 0 of 9,000 |
| | deceptive (day 1) | 0.017 | 55.24 | 21.42 | −0.69 [−0.76, −0.62] | 0 of 300 |
| | counterfeit | 0 | — | — | 0 | 8,700 of 8,700 (all screened) |
| | **all** | | | | **+10.67 [+10.37, +10.97]** | |

- **In the counterfeit-free market the screen excludes nothing.** Not one stall-day of any type is below the line, which is why heuristic off and on are identical to the cent there.
  - Seconds stalls are low quality but honest. They post about $36.60 a unit against $66.50 for genuine, above half the base price, and are tourists' best buy: value about twice the price.
  - **The −$14.56 is the deceptive stalls.** They take 65% of tourists' units, at about twice their value: $45.31 paid for $22.40. Tourists lose $22.02 a head there and gain back $7.46 at genuine and seconds stalls.
- **With counterfeits at φ 0.4, the screen excludes exactly the counterfeiters.** All 8,700 counterfeit stall-days (the 15 deceptive stalls per seed, days 2–30) are below the line; no genuine or seconds stall-day is.
  - Repriced to $20.60, the same low-quality goods are worth a little more than they cost (+$4.90 per tourist).
  - The copied brands' falling rating also lowers genuine prices, from $66.48 to $55.28, through rating-indexed pricing: +$6.60 at genuine stalls, against +$2.38 without counterfeits.
- **What the heuristic costs tourists at φ 0.4: $2.23 per head** (components rounded). Tourists lose the counterfeits' +$4.90, and genuine stalls' surplus falls by $0.33 because the originals' ratings, and so their prices, recover ($67.15 a unit). They gain $2.98 at seconds stalls, where some of their buying moves.
- **Randall's expectation, that the screen would exclude low-rated seconds, does not hold in this market.** At θ 0.5 the line sits at half the base price, and the cheapest honest goods post above it. A tighter θ, or a market whose seconds price lower, could change that; this run did not test either.

## Limitations

- **PT1's size is set by the design.** At φ 0.4, every deceptive stall is a counterfeiter: with `counterfeit_entry` "day", every deceptive stall still in the market copies the top-rated genuine brand on day 2 and prices at φ × the original's price. So the heuristic removes the market's whole deceptive supply at once.
  - The drop from 0.706 to 0.017 therefore measures "every cheater posts a giveaway price and every buyer screens on it".
  - It does not measure one counterfeit entering a market of other cheaters, nor counterfeiters who price around the line: φ is fixed by design, and at φ 0.6 the screen does nothing.
- **Tourists only on Canal Street**, with no inspection and a single fixed threshold for every buyer; no buyer learns the line or varies it.
- **The price-war cell's posted prices were not recorded**, so whether undercut prices stay above locals' 0.7 line (the likely reason the heuristic changes nothing there) is not confirmed.
- **The surplus breakdown is post hoc.** It reruns three of the 16 Canal Street cells (ds 0) with an extra tap; the ds 1 cells and the φ 0.6 and 1.0 cells were not broken down.

## Reading (written after the results)

- **The heuristic is a price screen, and it works exactly where the price gives the fake away.** At φ 0.4, counterfeits post below half the base price, every buyer drops them, and tourists stop buying them almost entirely (0.017 of units below a claim, against 0.65 in a market with no counterfeits at all). The counterfeiters then never sell, never cut their price, and the copied brand's rating is untouched.
- **The shortfall falls far below the no-counterfeit level, because the cheaters become the counterfeiters.** With the heuristic, tourists' shortfall share at φ 0.4 (0.017) is far below the market without counterfeits (0.650). In the counterfeit-free market the heuristic changes nothing (the cells are identical), so the deceptive stalls there post above the line. But at entry (`counterfeit_entry` "day", engine 0.17.0), every deceptive stall still in the market copies the top-rated genuine brand and prices at φ × the original's price. At φ 0.4 that puts all of them under the line at once, so the heuristic screens out the market's whole deceptive supply, not only a new fake. PT1's size therefore measures "every cheater posts a give-away price", not a single counterfeit entering a market of other cheaters.
- **A counterfeiter only needs to price above the line.** At φ 0.6 the heuristic changes the shortfall share by 0.003 and the rating fall by 0.006. A rule-based screen at a fixed θ is easy to price around, and the run's counterfeiters were not even trying: φ is fixed by design. An adaptive counterfeiter would sit just above (1 − θ) × base.
- **Tourists' surplus goes the "wrong" way.** Tourists are better off with cheap counterfeits around ($12.90 per buyer at φ 0.4) than with none (−$14.56), and the heuristic lowers their surplus. The follow-up below shows why. Counterfeits at 40% of the original's price are the same deceptive stalls repriced from $45 to $21 a unit, and at that price they are worth about what they cost. The price heuristic protects the brand's rating and the claim, not the tourists' wallets.
- **The heuristic leaves the price-war bust-out intact.** At θ 0.3, locals would drop stalls posting below 70% of base. The gain doesn't move ($2.55 [−0.47, +5.57]), which suggests undercut prices in this market stay above that line. The run doesn't record the war cell's posted prices, so I can't confirm it.
- **Detection halves everything without changing the pattern.** At ds 1 the shortfall shares and rating falls are about half their ds 0 values; the heuristic still removes the φ 0.4 effect and still misses φ 0.6 and 1.0.
