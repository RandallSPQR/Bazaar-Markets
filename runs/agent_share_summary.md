# Run A1 summary: the agent-share sweep (plan 2026-12-01, Stage 3, engine 1.3.2), seeds 800–819

**BLUF.**
- **Both confirmatory predictions are supported.**
  - **PS1** (no detection): each extra unit of agent share raises the bust-out gain by **+0.90 points of sales [+0.76, +1.05]** (least-squares slope over s, per seed).
  - **PS2** (detection, every local an agent): a bust-out **loses 2.87% of sales [−3.14, −2.60]**.
- **Without detection, a bust-out breaks even somewhere between s\* = 0.51 and 0.96 of locals** (95% seed bootstrap; the interpolated point is 0.74). In the other unit (D3), that is **0.55–0.69 of all buyers not inspecting** (0.4 tourists + 0.3 × s\*; point 0.62). In 1.1% of resamples the gain never reaches 0 by s = 1.
  - Both guesses fall inside the range. The plan's written guess was s\* ≈ 0.6 of locals (0.58 of all buyers). Randall's "about two thirds" was in the second unit: 0.667 of all buyers, which is s = 0.89 of locals.
  - The crossing is not sharp. The pointwise intervals include 0 at s 0.6 and 0.8, and at s = 1 the gain is only **+0.24% of sales [+0.01, +0.47]**, +$26.76 per stall [−2.87, +56.39].
- **With detection, agents hardly matter.** Every share loses 2.9–3.1% of sales; the gain moves from −3.08% at s 0 to −2.87% at s 1.
- **A bust-out, when it pays, pays on the last days.** Near s\* (s 0.6 and 0.8, ds 0), day 30 is the best bust-out day for 78 of 120 sampled stalls; the rest do best on day 28 (17) or 29 (25). No stall in any cell does best on day 20 or 25.
- **Harm moves onto the agents.** Without detection, the surplus agents lose to one stall's best bust-out rises from $34 at s 0.2 to $183 at s 1. The human locals' loss falls with their number (from $26 to $0). Tourists lose $117–162 at every share, with wide intervals.
- **The reputation effect E doubles when every local is an agent:** $3,742 [2,801, 4,683] at s 0, $7,266 [5,576, 8,956] at s 1; the paired difference is **+$3,524 [+2,712, +4,336]** (exploratory).

Record:
- Main run 2026-11-30 15:27–18:33 (3 h 06 min for A1 and A3 together, 880 jobs, 7 workers), code commit 72721c2, analysis at 0769163, `analysis/agent_shoppers.py` sha256 7a3b5c64…2d841 (frozen at 9f3f124, before any Stage 3 chain).
- Guards 0 over 8.1 million buyer-days (no fallbacks, idle choosers or stuck buyers).
- Pilot (C2, seeds 900–902): G1, G2-D, G2-s0, G2-th and G5 pass; G3 projected 3.18 h (`runs/pilot_agent_shoppers/gates.json`).
- Tests: `tests/test_v132.py` 12 passed (1.3.2 defaults reproduce 1.3.1 byte for byte). The full suite at 1.3.2 (`runs/tests_132.log`): 1,934 passed, 2 failed, 17 skipped. The 2 failures were `tests/test_reference_1_0.py` comparing configs with v1.0.0 without removing the two new 1.3.2 keys; fixed in the test at 7b781e8 (both pass), engine unchanged.
- Files: data `runs/agent_share.json`; plot `runs/agent_share_gain.svg` (post hoc, `analysis/agent_shoppers_plots.py`).
- Follow-ups (exploratory, post hoc, 2026-11-30, at Randall's request; D6): the best-day distribution and the s\* bootstrap, `analysis/agent_share_followup.py` → `runs/agent_share_followup.json`. They read the frozen run's per-seed results and change none of them.
- Deviations: D3 (s\* reported two ways). The plan names engine 1.3.1; the run uses 1.3.2, whose defaults reproduce 1.3.1 and which adds `buyers.agent_share`, as the plan's Stage 3 requires.

## Design

Reference market (`configs/reference_1_0.json`: stars at step 0.02, random tie-break, lexicographic choice, brands on; tourist 0.4, local 0.3, expert 0.3), 30 days. An agent shopper is a local who reads ratings and never inspects. Agent share s ∈ {0, 0.2, 0.4, 0.6, 0.8, 1.0} of locals (stream [day root, 53]) × detect_scale {0, 1}: 12 cells. Bust-out benchmark: 3 genuine stalls per seed (`default_rng([seed, 17])`), bust days 20, 25, 28, 29, 30 against never; gain = the best day's 30-day profit minus never, unfloored. Primary: per seed, Σ gains ÷ Σ honest revenue (% of sales). Mean and unadjusted 95% t over 20 seeds.

## Predictions

| Prediction | Contrast | Estimate | Verdict |
|---|---|---|---|
| **PS1** (confirmatory) | ds 0: slope of the primary gain over s | +0.90 points of sales per unit s [+0.76, +1.05] | **supported** |
| **PS2** (confirmatory) | ds 1, s = 1: primary gain | −2.87% [−3.14, −2.60] | **supported** |
| PS3 (exploratory) | ds 0: s\* where the seed-mean gain crosses 0 (linear interpolation) | 0.74 of locals (95% bootstrap 0.51–0.96); 0.62 of all buyers not inspecting (0.55–0.69) | guess 0.6 of locals (plan); "about two thirds" of all buyers (Randall); both inside the range |

![A1: gain over agent share](agent_share_gain.svg)

## Cells

Primary gain in % of honest sales, dollars per stall, and the number of the 60 stall-seeds whose best bust-out day is day 30.

| s | ds 0: % of sales | ds 0: $ per stall | ds 0: best day 30 | ds 1: % of sales | ds 1: $ per stall | ds 1: best day 30 |
|---|---|---|---|---|---|---|
| 0 | −0.65 [−0.83, −0.46] | −79.94 [−108.06, −51.81] | 50 | −3.08 [−3.30, −2.86] | −425.88 | 60 |
| 0.2 | −0.51 [−0.71, −0.30] | −62.53 [−92.21, −32.85] | 47 | −3.05 [−3.27, −2.84] | −428.95 | 60 |
| 0.4 | −0.33 [−0.54, −0.11] | −44.00 [−75.55, −12.46] | 42 | −2.95 [−3.18, −2.71] | −415.82 | 60 |
| 0.6 | −0.14 [−0.40, +0.13] | −23.20 [−58.28, +11.87] | 38 | −2.99 [−3.19, −2.79] | −424.13 | 60 |
| 0.8 | +0.06 [−0.18, +0.30] | +1.20 [−30.60, +33.00] | 40 | −2.98 [−3.18, −2.78] | −420.36 | 60 |
| 1 | +0.24 [+0.01, +0.47] | +26.76 [−2.87, +56.39] | 38 | −2.87 [−3.14, −2.60] | −407.82 | 59 |

## Buyer harm by group (exploratory)

Surplus in the never chain minus surplus in each stall's best bust-out chain, summed over the group's buyers, mean over the 3 stalls; dollars per bust-out stall. Positive means the group loses. Groups change size with s (agents grow, human locals shrink).

| s | ds 0: agents | ds 0: human locals | ds 0: tourists | ds 0: experts | ds 1: agents | ds 1: tourists |
|---|---|---|---|---|---|---|
| 0 | 0 | 25.79 [14.34, 37.25] | 116.50 [40.26, 192.73] | 9.97 [5.68, 14.27] | 0 | 33.26 [−27.87, 94.38] |
| 0.2 | 34.10 [14.88, 53.31] | 16.79 [9.39, 24.20] | 124.76 [45.86, 203.66] | 10.44 | 13.57 [2.78, 24.36] | 44.05 |
| 0.4 | 74.81 [47.01, 102.61] | 12.84 [7.36, 18.32] | 143.14 [65.26, 221.02] | 10.91 | 22.59 [8.94, 36.23] | 56.00 |
| 0.6 | 109.89 [76.44, 143.33] | 9.03 [4.85, 13.22] | 162.25 [82.72, 241.77] | 11.49 | 23.68 [7.66, 39.69] | 39.10 |
| 0.8 | 135.56 [104.97, 166.15] | 3.34 [1.40, 5.28] | 156.86 [76.84, 236.89] | 11.05 | 37.23 [17.96, 56.50] | 52.57 |
| 1 | 182.60 [140.85, 224.34] | 0 | 157.71 [78.02, 237.40] | 11.09 | 73.14 [40.26, 106.02] | 22.46 [−24.70, 69.63] |

At ds 1, human locals' harm is between −$1.10 and +$3.21 with every interval including 0, and experts' is $6.35–6.71.

## Reputation effect (exploratory)

E = J(R) − J(W_g), `analysis/brand_equity_stars` at prior_n 400, t40 (60 days, 3 owners per seed, royalty 0.10), with the agent share added.

| | E, $ per owner |
|---|---|
| s 0 | 3,742.10 [2,800.91, 4,683.30] |
| s 1 | 7,265.94 [5,575.80, 8,956.09] |
| s 1 − s 0 (paired) | +3,523.84 [+2,711.73, +4,335.96] |

For comparison, the stars run (seeds 330–349) found E = $4,040 at the same speed and t40.

## Follow-up: best bust-out day and the range of s\* (exploratory, post hoc)

Written 2026-11-30 after the results, at Randall's request (D6).

**Best bust-out day.** For each of the 60 stall-seeds per cell (3 stalls × 20 seeds), this is the day among 20, 25, 28, 29 and 30 whose 30-day profit is highest, whether or not it beats never. Each cell lists the number of stall-seeds whose best day is 20, 25, 28, 29 and 30, in that order.

| s | ds 0 | ds 1 |
|---|---|---|
| 0 | 0, 0, 4, 6, 50 | 0, 0, 0, 0, 60 |
| 0.2 | 0, 0, 6, 7, 47 | 0, 0, 0, 0, 60 |
| 0.4 | 0, 0, 6, 12, 42 | 0, 0, 0, 0, 60 |
| 0.6 | 0, 0, 9, 13, 38 | 0, 0, 0, 0, 60 |
| 0.8 | 0, 0, 8, 12, 40 | 0, 0, 0, 0, 60 |
| 1 | 0, 0, 9, 13, 38 | 0, 0, 0, 1, 59 |

- **Near s\*.** The two shares on either side of s\* are 0.6 and 0.8. There, day 30 is best for 38 and 40 of 60 stall-seeds (63% and 67%), 78 of 120 together; day 29 for 25 and day 28 for 17.
- **Earlier days.** Neither day 20 nor day 25 is best for any stall in any cell. More agents move some stalls from day 30 to days 28–29 (10 of 60 at s 0, 22 at s 1), but no further.
- **Reading.** The best bust-out in this market is a last-three-days cash-in. Agents make it pay a little more, not earlier.

**s\* as a range.** Method:
- Resample the 20 seeds 10,000 times with replacement, using the same seeds at every share (`default_rng(20261130)`).
- Recompute the ds 0 seed-mean gain at each share, and take its first zero crossing by linear interpolation (the main run's method).
- Count a resample whose gain stays below 0 up to s = 1 as s\* above 1. That happened in 109 of 10,000 (1.1%). No resample had a gain of 0 or more at s = 0.

| | 2.5th percentile | median | 97.5th percentile |
|---|---|---|---|
| s\*, share of locals | 0.51 | 0.74 | 0.96 |
| share of all buyers not inspecting | 0.55 | 0.62 | 0.69 |

The range covers both guesses: the plan's 0.6 of locals, and Randall's two thirds of all buyers (s 0.89). The data cannot tell them apart. What they do show is that the crossing is above half of locals and, in 99% of resamples, at or below all of them.

## Reading (written after the results)

- **In this market, inspecting locals deter a bust-out by about 0.9% of sales, and that is all that keeps it from paying without detection.** With no agents, a bust-out loses 0.65% of sales. Turning every local into an agent moves that to a small gain. Tourists (0.4) never inspect and experts (0.3) keep inspecting throughout, so the locals are the only margin the sweep moves.
- **s\* is a rough number.** It comes from interpolating seed means, as the plan specifies. The gains near it are within a few tenths of a percent of zero, and only s = 1 has an interval that excludes 0 (by 0.01 points). The seed bootstrap added afterwards puts it at 0.51–0.96 of locals (see the follow-up above). On Randall's unit, the gain turns positive at 0.62 of all buyers not inspecting; his two-thirds guess (0.667) falls where the gain is positive but its interval still includes 0.
- **Detection swamps the agent effect.** With inspectors at full strength, a bust-out loses about 3% of sales whether locals inspect or not. The agents add about 0.2 points, not enough to matter. Agents change who is exposed, not whether cheating pays.
- **Agents carry the harm that inspection used to stop.** The agents' loss grows faster than their number: at s 1 they lose $183 per bust-out stall against the $26 the human locals lost at s 0. Agents read ratings and never inspect, so a seller who has built a rating can sell them bad goods until the rating catches up.
- **Ratings are worth about twice as much to a brand when every local shops by them.** E rises from $3,742 to $7,266. This is the same mechanism read from the honest side: buyers who rely on the displayed rating reward the rating more, both for genuine brands and for a seller cashing in on one.
- **Best bust-out day.** Without detection, day 30 is best for 38–50 of 60 stall-seeds and the rest bust on day 28 or 29; no stall does best on days 20 or 25. More agents push a few more stalls to an earlier day (day 30 for 50 at s 0, 38 at s 1). With detection, day 30 is best for 59–60, so a cash-in only pays, if at all, on the last day.


## Follow-up: end-game and mid-market cash-in gains (D8.5, exploratory, post hoc)

Each sampled stall's gain is labelled by its best bust-out day:
- **end-game:** day 30, the market's last day;
- **mid-market:** day 20 to 29.

The estimand is split additively, seed by seed. `analysis/endgame_split.py`, `runs/endgame_split.json`; the end-game and mid-market parts add up to the published estimand in every seed (240 of 240). Intervals are 95% t over seeds.

| Cell | End-game part (% of revenue) | Mid-market part (% of revenue) | Total | Seeds | Stalls end-game / mid-market |
|---|---|---|---|---|---|
| A1|s0.2|ds0 | -0.517 [-0.690, -0.344] | +0.010 [-0.079, +0.099] | -0.507 [-0.714, -0.300] | 20 | 47 / 13 |
| A1|s0.2|ds1 | -3.054 [-3.269, -2.839] | +0.000 [+0.000, +0.000] | -3.054 [-3.269, -2.839] | 20 | 60 / 0 |
| A1|s0.4|ds0 | -0.258 [-0.394, -0.122] | -0.068 [-0.224, +0.088] | -0.326 [-0.540, -0.112] | 20 | 42 / 18 |
| A1|s0.4|ds1 | -2.946 [-3.176, -2.715] | +0.000 [+0.000, +0.000] | -2.946 [-3.176, -2.715] | 20 | 60 / 0 |
| A1|s0.6|ds0 | -0.148 [-0.305, +0.010] | +0.012 [-0.185, +0.208] | -0.136 [-0.403, +0.131] | 20 | 38 / 22 |
| A1|s0.6|ds1 | -2.988 [-3.185, -2.791] | +0.000 [+0.000, +0.000] | -2.988 [-3.185, -2.791] | 20 | 60 / 0 |
| A1|s0.8|ds0 | -0.093 [-0.238, +0.052] | +0.154 [-0.017, +0.325] | +0.061 [-0.182, +0.305] | 20 | 40 / 20 |
| A1|s0.8|ds1 | -2.977 [-3.177, -2.777] | +0.000 [+0.000, +0.000] | -2.977 [-3.177, -2.777] | 20 | 60 / 0 |
| A1|s0|ds0 | -0.624 [-0.801, -0.447] | -0.024 [-0.100, +0.052] | -0.648 [-0.833, -0.463] | 20 | 50 / 10 |
| A1|s0|ds1 | -3.077 [-3.298, -2.857] | +0.000 [+0.000, +0.000] | -3.077 [-3.298, -2.857] | 20 | 60 / 0 |
| A1|s1|ds0 | +0.032 [-0.068, +0.132] | +0.207 [+0.015, +0.400] | +0.239 [+0.008, +0.471] | 20 | 38 / 22 |
| A1|s1|ds1 | -2.782 [-3.119, -2.445] | -0.088 [-0.273, +0.096] | -2.870 [-3.141, -2.599] | 20 | 59 / 1 |

**Reading (written after the results).**
- **Where gains are positive, they are mid-market.** At s 0.8 and 1 with no detection, the gain comes from switches before the last day.
- **The end-game part is about zero or negative in every cell but one** (s 1, ds 0, +0.03). A stall whose best day is 30 is mostly one for which cashing in doesn't pay at all: day 30 is the least costly day, not a profitable one.
- **With detection (ds 1)** almost every stall's best day is 30, and the whole loss sits there.
