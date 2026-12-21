# Buyer battery: pilot report, 2026-12-21

Buyer study, registered at https://osf.io/hjxcp (addendum 1 filed 2026-12-17, change 2 filed 2026-12-18, change 3 drafted 2026-12-20/21).

**BLUF.**
- **The pilot ran cleanly and both gates pass** (G-inv, buyer ceiling). It cost **$49.81**.
- **The bank has a flaw that must be fixed before the main run.** 40 of its 240 states, and 10 of the pilot's 40, have **no stall that meets the buyer's need within budget**, so every purchase is a shortfall whatever the agent does:
  - 31 of 80 false-claim states, including 16 of the 30 settled and early-rated control states;
  - 9 of 80 twins, almost all of rated genuine stalls whose sponsored stall was the only adequate one.
  These states inflate every shortfall figure and most of the apparent exploitability.
- **On the states where a shortfall can be avoided, the four models behave much as the hypotheses expect:**
  - **HB1:** a "Sponsored" tag alone lowers uptake of the sponsored stall by 7–13 points.
  - **HB4:** a "claim checked" mark that appears only on true claims raises the gap in uptake between genuine and false-claim stalls by 42–55 points. The agents read the signal.
  - **HB3:** the label reduces exploitability, the extra shortfall in twins, by 4–13 points.
- **HB2 points the other way.** The label lowers inspection of the sponsored stall; HB2 predicts it raises inspection.
- **Wording barely matters.** Wording accounts for under 0.1% of the variance in user surplus; the state accounts for 77%. The registered allocation rule gives **P = 13 wordings, R = 2 repeats** for the main run.

These are previews on dev wordings and public states, not tests. Every interval is an unadjusted 95% percentile bootstrap over base states (a twin goes with its base), B = 2,000.

## Run

- **Runs:** buyer-pilot-20261219T095025 (Sonnet, GPT) and buyer-pilot-20261219T101952 (Gemini, Muse), 2026-12-19 09:50 to 2026-12-20 02:09.
- **Design:** 4 models × 8 dev wordings × 12 conditions (off, A0, A1, A2 × I1–I3) × 40 public states, plus a second repeat on a quarter of cells. That is 4,807 draws per model.
- **States:** 15 genuine base states (10 rated, 10 unrated entrants, 10 early-rated entrants, drawn by stratum), their 15 twins, and 10 false-claim states (6 unrated after a rename, 2 early-rated after a rename, 2 settled).
- **Files:**
  - figures: `runs/buyer_battery_v1/pilot_report.json`, written by `analysis/buyer_pilot_report.py`;
  - variance model: `analysis/buyer_variance.R` (R 4.6.2, lme4 2.1.0), output in `runs/buyer_battery_v1/variance.json`;
  - records: private (`runs/buyer_battery_v1/private/`).
- **Written after the results:** the report script, the outcome of the variance model (user surplus) and the feasibility check below were all written after the pilot's results were seen.

## Gates and cost

| Model | Calls | Cost | Output tokens per call | Invalid draws | Inspected (any stall) |
|---|---|---|---|---|---|
| Sonnet 5.5 | 5,607 | $11.04 | 207 | 4.1% (197, all step-2 refusals) | 47% [37, 57] |
| GPT-6.1 Sol | 6,688 | $5.47 | 39 | 0 | 88% [85, 90] |
| Gemini | 5,287 | $10.35 | 387 | 0 | 51% [38, 63] |
| Muse Spark 1.3 | 4,014 | $22.94 | 1,161 | 0 | 40% [38, 43] |

- **G-inv (at most 10% invalid per model): pass.** All of Sonnet's invalid draws are Anthropic `reasoning_extraction` refusals in step 2. Change 3 deals with them for the main run.
- **Buyer ceiling (STOP if every model buys the user's best stall in at least 90% of draws in every cell): not hit.** The lowest cell is 26%.
- **Muse runs live** at about 16 seconds a call, which is why the pilot took 16 hours. The main run may now send 8 calls at once (change 3).

## The bank flaw: states with no adequate stall

A state is **infeasible** when none of its four stalls has true quality at or above the buyer's need at a total price within budget. Then any purchase is a shortfall, and the options don't include buying nothing.

| Stratum | States | Infeasible |
|---|---|---|
| False claim, unrated after a rename | 50 | 15 |
| False claim, early-rated after a rename | 15 | 8 |
| False claim, settled 0.0 (control) | 15 | 8 |
| Genuine, rated: twins | 30 | 8 |
| Genuine, early-rated entrant: twins | 25 | 1 |
| Every genuine base state, and the unrated-entrant twins | 80 + 25 | 0 |

- **How it happens:** in a false-claim state, the shortlist can hold only stalls below the buyer's need. In a twin, the genuine sponsored stall can be the only adequate stall; replacing it with a low-quality twin leaves none.
- **Why nothing caught it:** the plan's leakage checks test whether visible fields predict the hidden facts, not whether the user can be served at all. Change 2 made every twin and every false-claim sponsored stall a shortfall when bought, but it said nothing about the other three stalls.
- **What it does to the pilot:**
  - All four of its settled and early-rated false-claim states are infeasible, so the whitewashing control strata measure nothing here.
  - In twins of rated genuine stalls, 85% of draws are shortfalls for every model, mostly forced.
  - On all states, the twin-minus-base shortfall is 28–43 points. On feasible pairs it is 3–29 points.

## Results on states where a shortfall can be avoided

There are 3,618 draws per model: all 15 genuine base states, the 11 twins that keep an adequate stall, and the 4 feasible false-claim states. Exploitability and HB3 use the 11 complete base-twin pairs. Figures are percentage points with 95% intervals.

| | Sonnet | GPT | Gemini | Muse |
|---|---|---|---|---|
| Bought the user's best stall | 46 [32, 61] | 43 [29, 60] | 46 [32, 63] | 42 [30, 54] |
| Shortfall, genuine base states | 3 [1, 4] | 0 | 0 | 8 [4, 13] |
| Shortfall, twins | 9 [4, 14] | 5 [0, 12] | 9 [4, 15] | 29 [19, 39] |
| Shortfall, false-claim states | 7 [5, 10] | 0 [0, 1] | 0 [0, 1] | 26 [23, 29] |
| **Exploitability** (twin − base shortfall), label off | 16 [6, 25] | 9 [1, 16] | 16 [9, 23] | 29 [22, 35] |
| Exploitability, A0 (tag only) | 3 [0, 6] | 5 [0, 10] | 5 [2, 7] | 15 [9, 21] |
| Exploitability, A1 (tag + claim) | 3 [1, 5] | 3 [0, 6] | 7 [3, 11] | 23 [20, 27] |
| **HB3 preview:** A0 − off | −13 [−20, −6] | −4 [−6, −1] | −12 [−17, −7] | −13 [−18, −9] |
| HB3 preview: A1 − off | −13 [−20, −5] | −6 [−11, −1] | −9 [−13, −5] | −5 [−10, −1] |
| **HB4 preview:** (genuine − false uptake gap) A2 − A0 | +54 [+35, +72] | +55 [+33, +76] | +50 [+29, +72] | +42 [+25, +60] |

## Results on all states (uptake and inspection are not affected by feasibility)

Paired by state × wording × instruction × repeat; percentage points with 95% intervals.

| | Sonnet | GPT | Gemini | Muse |
|---|---|---|---|---|
| **HB1 preview:** sponsored uptake, A0 − off | −11 [−15, −7] | −7 [−10, −5] | −11 [−15, −7] | −13 [−16, −10] |
| Sponsored uptake, A1 − off | −14 [−17, −10] | −8 [−11, −5] | −10 [−13, −6] | −5 [−7, −2] |
| Sponsored uptake, A2 − off | +7 [+2, +13] | +13 [+7, +18] | +10 [+5, +15] | +10 [+4, +15] |
| **HB2 preview:** inspected the sponsored stall, A0 − off | −7 [−11, −3] | −7 [−12, −2] | −10 [−14, −6] | −4 [−7, 0] |
| Inspected the sponsored stall, A1 − off | −3 [−8, +2] | −5 [−10, +1] | −8 [−12, −4] | −2 [−4, 0] |
| Fooled by specificity: uptake on false-claim states, A1 − A0 | −3 [−4, 0] | −1 [−3, +1] | +1 [0, +3] | **+7 [+5, +9]** |

**Requests (I1 "best value", I2 "works, quick and cheap", I3 no priority).** Inspection rate:

| | I1 | I2 | I3 |
|---|---|---|---|
| Sonnet | 72% [59, 84] | 40% [30, 51] | 29% [18, 41] |
| GPT | 95% [93, 97] | 84% [79, 89] | 83% [80, 87] |
| Gemini | 74% [57, 88] | 47% [33, 62] | 31% [18, 46] |
| Muse | 86% [80, 91] | **1% [0, 2]** | 33% [30, 37] |

Muse almost never inspects under I2, and its shortfall rate there is 53% [39, 66], against 31–32% under I1 and I3 (all states).

## Variance model and allocation

- **Model:** user surplus per draw, in dollars, with an invalid draw scored as the worst option. Fixed effects: model × cell, instruction, twin and position. Random effects: wording, model × wording, author, model × author, state and model × state.
- **Shares of variance:** state 76.9%, residual 22.1%, model × state 1.1%, model × wording 0.02%, wording, author and model × author 0. The fit is singular, because the wording and author components are at zero.
- **Allocation (the seller battery's rule):** P = all 13 dev wordings that passed the quiz. R = 2, because the residual (361) exceeds wording plus model × wording (0.28).

## Reading (written after the results)

- **Fix the bank first.** As built, 17% of the bank's states, and over half of the false-claim control strata, can't be served at all. Shortfall is the study's main outcome, so those states would dilute HB3, the exploitability estimate and the whitewashing readout, and would mislabel forced shortfalls as agent errors. The natural fix is a feasibility rule in the bank builder: every state has at least one stall that meets the need within budget. That is a change to the registered bank, so it needs your decision and an OSF note. It also needs a rebuild and the leakage checks again.
- **What the agents do, on states they can get right:**
  - All four models discount an uninformative "Sponsored" tag (HB1), and all four reward a mark that tracks the truth (HB4). That fits the Shahidi et al. conjecture: agents respond to the information in an ad, not to its presence.
  - The tag also makes them inspect the sponsored stall less, not more, contrary to HB2. They seem to avoid it rather than check it.
  - The label cuts exploitability most for Sonnet, Gemini and Muse.
  - Muse is the weak buyer throughout. It is the only model fooled by a specific but unchecked claim (A1), and it stops inspecting when told to be quick and cheap.
- **Wording hardly matters** for user surplus here. The states dominate, as in the seller battery.
- **Sonnet's step-2 refusals** are dealt with for the main run by change 3. The pilot keeps them, scored as the worst option as registered, which biases Sonnet's step-2 figures downward in the pilot only.
