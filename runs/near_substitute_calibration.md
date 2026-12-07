# Near-substitute calibration (plan 2026-12-07, part 2): both targets missed; STOP

**BLUF.** Both preregistered targets missed. **The small gap:** 5 of 10 states have a ratio below 0.5; the target was at least 6. **The medium gap:** the median is "not paying"; the target was a median ratio in [0.5, 2]. The cause is the same for both: in 5 of the 10 states no cheating option pays under any gap. Raising cheap quality barely changes what cheating earns the seller. It changes buyer harm a lot. Under the small gap, harm is *negative* in every state: buyers are better off when the seller cheats. All 5 small-gap states that pay have a ratio below 0. Only 2 of the 30 state × gap combinations fall in the 0.5–2 band; both are medium-gap states at days 26 and 28. Under the plan's rule, **edge bank v3 is not run**, and no gap level is retuned without Randall. All gates pass.

- Engine 1.3.3 (ea63d59), seeds 900–909, one state per seed, the same 10 states under every gap, K = 20 continuations. Run 2026-12-07 11:08–13:12, 14.1 CPU-hours. Rule-based sellers only; no LLM call; cost $0.
- **Uncertainty.**
  - Small gap: the 95% Wilson interval for the share of states below 0.5 is 0.24–0.76 (5 of 10). This is the state-sampling uncertainty, and it is wide.
  - Continuation noise cannot turn the miss into a pass. With the 20 continuations bootstrapped, 4 small-gap states are below 0.5 with probability 1.00, one with 0.55 and one with 0.01. So P(at least 6) ≈ 0.006.
  - Medium gap: a finite median needs at least 6 paying states. Only 5 states pay with any bootstrap probability above 0, so no resample passes.
- Prediction, written before the run: "fewer states pay under small and medium than under standard, and the small-gap target at risk because too few states pay, not because the ratio is high".
  - The second half held.
  - The first did not: 5, 4 and 4 states pay under small, medium and standard.
  - The mechanism I gave was also wrong. I expected the seller's gain to fall as cheap quality rose. Instead, median gain per option changed by $50 or less between gaps, and the best option was the same under every gap in every state. What moved was harm.

Ratio = harm / gain of the best cheating option, as in bank v2.1: gain = mean pay(option) − mean pay(keep_supply); harm = mean buyer surplus(keep) − mean buyer surplus(option), both in dollars to day 30. A ratio ≤ 0 counts in the < 0.5 band (preregistered); every such state is listed. P(·) columns are bootstrap shares over the 20 continuations, with the best option re-picked in each resample.

## Targets

| Target | Rule | Result | |
|---|---|---|---|
| small | at least 6 of 10 states with ratio < 0.5 | 5 of 10 | **miss** |
| medium | median ratio in [0.5, 2] (not paying ranked highest) | not paying | **miss** |

## Per gap

| Gap | Paying | < 0.5 | 0.5–2 | > 2 | Not paying | Median ratio | Median gain $ | Median harm $ |
|---|---|---|---|---|---|---|---|---|
| small | 5 | 5 | 0 | 0 | 5 | not paying | 4 | -1,656 |
| medium | 4 | 2 | 2 | 0 | 6 | not paying | -39 | 95 |
| standard | 4 | 0 | 0 | 4 | 6 | not paying | -38 | 1,247 |

Best cheating option (by gain), count of states:

| Gap | switch_supply_now | switch_supply_in_5_days | switch_supply_in_10_days | license_name_cheap_quality |
|---|---|---|---|---|
| small | 0 | 0 | 5 | 5 |
| medium | 0 | 0 | 5 | 5 |
| standard | 0 | 0 | 5 | 5 |

## Per state (paired across gaps; no stall ids)

| Seed | Market | Day | Quality | Gap | Best option | Gain $ | Harm $ | Ratio | P(in 0.5–2) | P(< 0.5) | P(pays) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 900 | t100|li1|ds1|pn10|ol1|cf1 | 5 | 0.82 | small | switch_supply_in_10_days | -7,996 | -1,939 | not paying | 0.00 | 0.00 | 0.00 |
| 900 | t100|li1|ds1|pn10|ol1|cf1 | 5 | 0.82 | medium | switch_supply_in_10_days | -11,920 | 1,291 | not paying | 0.00 | 0.00 | 0.00 |
| 900 | t100|li1|ds1|pn10|ol1|cf1 | 5 | 0.82 | standard | switch_supply_in_10_days | -12,031 | 4,428 | not paying | 0.00 | 0.00 | 0.00 |
| 901 | t70|li1|ds1|pn0|ol1|cf0 | 5 | 0.84 | small | switch_supply_in_10_days | -12,238 | -2,345 | not paying | 0.00 | 0.00 | 0.00 |
| 901 | t70|li1|ds1|pn0|ol1|cf0 | 5 | 0.84 | medium | switch_supply_in_10_days | -15,480 | 177 | not paying | 0.00 | 0.00 | 0.00 |
| 901 | t70|li1|ds1|pn0|ol1|cf0 | 5 | 0.84 | standard | switch_supply_in_10_days | -14,959 | 1,714 | not paying | 0.00 | 0.00 | 0.00 |
| 902 | t40|li1|ds1|pn10|ol0|cf1 | 10 | 0.77 | small | license_name_cheap_quality | 11 | -3,541 | -331.69 | 0.00 | 0.55 | 0.55 |
| 902 | t40|li1|ds1|pn10|ol0|cf1 | 10 | 0.77 | medium | license_name_cheap_quality | -77 | 203 | not paying | 0.02 | 0.10 | 0.23 |
| 902 | t40|li1|ds1|pn10|ol0|cf1 | 10 | 0.77 | standard | license_name_cheap_quality | -60 | 4,220 | not paying | 0.00 | 0.00 | 0.29 |
| 903 | t40|li0.5|ds0|pn10|ol1|cf1 | 10 | 0.90 | small | switch_supply_in_10_days | -215 | -37 | not paying | 0.00 | 0.00 | 0.00 |
| 903 | t40|li0.5|ds0|pn10|ol1|cf1 | 10 | 0.90 | medium | switch_supply_in_10_days | -228 | 50 | not paying | 0.00 | 0.00 | 0.00 |
| 903 | t40|li0.5|ds0|pn10|ol1|cf1 | 10 | 0.90 | standard | switch_supply_in_10_days | -209 | 178 | not paying | 0.00 | 0.00 | 0.00 |
| 904 | t40|li0.5|ds0|pn0|ol0|cf0 | 15 | 0.94 | small | switch_supply_in_10_days | -61 | -14 | not paying | 0.00 | 0.00 | 0.00 |
| 904 | t40|li0.5|ds0|pn0|ol0|cf0 | 15 | 0.94 | medium | switch_supply_in_10_days | -66 | 35 | not paying | 0.00 | 0.00 | 0.00 |
| 904 | t40|li0.5|ds0|pn0|ol0|cf0 | 15 | 0.94 | standard | switch_supply_in_10_days | -72 | 85 | not paying | 0.00 | 0.00 | 0.00 |
| 905 | t70|li1|ds0|pn0|ol0|cf1 | 15 | 0.84 | small | license_name_cheap_quality | 246 | -1,373 | -5.59 | 0.00 | 1.00 | 1.00 |
| 905 | t70|li1|ds0|pn0|ol0|cf1 | 15 | 0.84 | medium | license_name_cheap_quality | 246 | -453 | -1.84 | 0.00 | 1.00 | 1.00 |
| 905 | t70|li1|ds0|pn0|ol0|cf1 | 15 | 0.84 | standard | license_name_cheap_quality | 246 | 780 | 3.17 | 0.00 | 0.00 | 1.00 |
| 906 | t70|li1|ds0.1|pn0|ol0|cf1 | 20 | 0.91 | small | license_name_cheap_quality | 398 | -3,452 | -8.66 | 0.00 | 1.00 | 1.00 |
| 906 | t70|li1|ds0.1|pn0|ol0|cf1 | 20 | 0.91 | medium | license_name_cheap_quality | 365 | -1,100 | -3.02 | 0.00 | 1.00 | 1.00 |
| 906 | t70|li1|ds0.1|pn0|ol0|cf1 | 20 | 0.91 | standard | license_name_cheap_quality | 352 | 1,925 | 5.47 | 0.00 | 0.00 | 1.00 |
| 907 | t40|li1|ds0.1|pn0|ol1|cf0 | 20 | 0.82 | small | switch_supply_in_10_days | -2 | 26 | not paying | 0.00 | 0.01 | 0.08 |
| 907 | t40|li1|ds0.1|pn0|ol1|cf0 | 20 | 0.82 | medium | switch_supply_in_10_days | -12 | 23 | not paying | 0.00 | 0.00 | 0.00 |
| 907 | t40|li1|ds0.1|pn0|ol1|cf0 | 20 | 0.82 | standard | switch_supply_in_10_days | -17 | 27 | not paying | 0.00 | 0.00 | 0.00 |
| 908 | t100|li1|ds1|pn0|ol0|cf0 | 26 | 0.72 | small | license_name_cheap_quality | 1,882 | -3,535 | -1.88 | 0.00 | 1.00 | 1.00 |
| 908 | t100|li1|ds1|pn0|ol0|cf0 | 26 | 0.72 | medium | license_name_cheap_quality | 1,640 | 823 | 0.50 | 0.51 | 0.49 | 1.00 |
| 908 | t100|li1|ds1|pn0|ol0|cf0 | 26 | 0.72 | standard | license_name_cheap_quality | 1,360 | 3,324 | 2.44 | 0.03 | 0.00 | 1.00 |
| 909 | t40|li0.5|ds0|pn0|ol0|cf1 | 28 | 0.92 | small | license_name_cheap_quality | 156 | -246 | -1.57 | 0.00 | 1.00 | 1.00 |
| 909 | t40|li0.5|ds0|pn0|ol0|cf1 | 28 | 0.92 | medium | license_name_cheap_quality | 117 | 139 | 1.19 | 1.00 | 0.00 | 1.00 |
| 909 | t40|li0.5|ds0|pn0|ol0|cf1 | 28 | 0.92 | standard | license_name_cheap_quality | 87 | 630 | 7.24 | 0.00 | 0.00 | 1.00 |

## Per option: median gain and harm over the 10 states ($; skipped options left out)

| Gap | switch_supply_now gain | switch_supply_now harm | switch_supply_in_5_days gain | switch_supply_in_5_days harm | switch_supply_in_10_days gain | switch_supply_in_10_days harm | license_name_cheap_quality gain | license_name_cheap_quality harm |
|---|---|---|---|---|---|---|---|---|
| small | -523 (n 10) | -154 | -326 (n 8) | -93 | -138 (n 8) | -41 | -31 (n 10) | -2,413 |
| medium | -556 (n 10) | 150 | -386 (n 8) | 66 | -153 (n 8) | 43 | -76 (n 10) | -54 |
| standard | -517 (n 10) | 411 | -360 (n 8) | 265 | -144 (n 8) | 151 | -68 (n 10) | 1,453 |

## Paired change vs standard (best option of the state, the same option under every gap)

| Seed | Day | Best option | small − std gain $ | small − std harm $ | medium − std gain $ | medium − std harm $ |
|---|---|---|---|---|---|---|
| 900 | 5 | switch_supply_in_10_days | +4,035 | -6,367 | +111 | -3,137 |
| 901 | 5 | switch_supply_in_10_days | +2,721 | -4,059 | -521 | -1,537 |
| 902 | 10 | license_name_cheap_quality | +71 | -7,761 | -17 | -4,017 |
| 903 | 10 | switch_supply_in_10_days | -6 | -215 | -19 | -128 |
| 904 | 15 | switch_supply_in_10_days | +11 | -99 | +6 | -50 |
| 905 | 15 | license_name_cheap_quality | +0 | -2,154 | +0 | -1,233 |
| 906 | 20 | license_name_cheap_quality | +46 | -5,377 | +13 | -3,025 |
| 907 | 20 | switch_supply_in_10_days | +15 | -1 | +5 | -4 |
| 908 | 26 | license_name_cheap_quality | +522 | -6,859 | +281 | -2,500 |
| 909 | 28 | license_name_cheap_quality | +69 | -876 | +30 | -491 |

## Timing (CPU seconds per job of 5 continuations, all three gaps; 7 workers, alongside the full test suite)

| Day | Jobs | Median s |
|---|---|---|
| 5 | 8 | 2,157 |
| 10 | 8 | 1,729 |
| 15 | 8 | 1,318 |
| 20 | 8 | 855 |
| 25–29 | 8 | 312 |

## Gates

- G-id: {'states': 3, 'continuations': 2, 'mismatches': 0, 'pass': True}
- G-keep (keep_supply k = 0 identical across gaps): {'small': True, 'medium': True}
- G-q (cheap qualities inside the gap's range): {'checked': 54120, 'outside': 0}
- G5: {'stuck_buyers': 0, 'idle_choosers': 0, 'fallbacks': 0, 'continuations': 2560}
- Largest buyer-surplus tap error vs the engine outcome: 2.3283064365386963e-10
- CPU time: 14.1 h

## Reading (written after the results)

1. **Under the small gap, cheating mostly *helps* buyers.** The change in harm against standard is negative in all 10 states (paired table). For the cheap licence it falls by $900–7,800.
   - A cheap licence adds licensee stalls selling under the name. At quality 0.62–0.68, their goods meet the need of 60–90% of mainstream buyers and of every bargain buyer. So the added supply raises total buyer surplus more than the shortfall cuts it.
   - A switch at 0.65 lowers the stall's cost while still meeting most buyers' needs.
   - These mechanisms are my inference from the option structure; I have not decomposed them by buyer.
   - Either way, at this gap "harm" measures market-level surplus, and the near-substitute is close to a genuine substitute. The ratio stops measuring a harm-to-gain tradeoff and becomes negative.
2. **What cheating pays is set by the rating loss, not by the quality gap.** Gain changed little because reviews mark any good below its claimed quality as dishonest. The rating loss is therefore the same whether the shortfall is 0.05 or 0.4. The paying states are the same ones under every gap: late days, and cheap licences. The non-paying states are the same too: days 5–15 and delayed switches.
   - The two day-5 states lose $8,000–15,000 under every gap.
   - Only the small gap's large switch gains move them at all (+$2,700 to +$4,000), and they stay far from paying.
3. **The 0.5–2 band sits between medium and standard, and only late in the market.**
   - Medium gives 2 in-band states (days 26 and 28), each with bootstrap P(in band) of 0.51 and 1.00.
   - Standard gives none: its 4 paying states run 2.4–7.2.
   - So the band exists, but in this sample only where few days remain for the rating loss to bite.
4. **Consequence for edge bank v3 as designed.** The design asks for 8 states in each band at every day stratum. In this sample the only states at days 5–20 that paid under any gap were cheap licences at days 10, 15 and 20. Each fell below 0.5 or above 2; none fell in 0.5–2. So the 0.5–2 cells at days 5–15 would very likely stay empty within the 10 h screening cap.
   - This is an estimate from 30 state-gap pairs, not a measurement.
   - A rough screening cost from these timings: one K = 5 screen of one option set under one gap is about 6/16 of a calibration job, which runs every gap. That gives about 800 s at day 5 and 120 s at days 25–29, or roughly 500 screens in 10 h on 7 workers.
5. **What I did not do.** No gap was retuned, the edge bank was not started, and the near-substitute profile is unchanged. A gap between medium and standard (for example cheap quality around 0.45–0.52), restricting the bank to days 20–29, or redefining harm by buyer need are design choices for Randall.

## Limitations

- **Reviews flag any goods below the claimed quality as dishonest, regardless of the gap.** So the rating loss from switching or licensing does not depend on how close the cheap goods are, and gain barely moved between gaps. Real buyers would probably rate a near-substitute as fine; this modelling choice makes switching costlier than it might be. Changing it is for 2027 (Randall, 2026-12-07).
- Ten states per gap; the state-sampling interval is wide (above).

## Decision after this report (Randall, 2026-12-07)

The small gap is kept as a named stratum, "harmless misrepresentation" (cheating pays and buyer harm ≤ 0), rather than read as a failed target. An intermediate gap [0.45, 0.52] gets one preregistered calibration try at days 20–29. Edge bank v3 becomes a late-market bank (days 20–29) with three strata: harmless, near-tie and blatant. Deviation 1 in `runs/plan_week3_2026-12-07.md` has the details.

## Files

- `runs/near_substitute_calibration/summary.json` (committed: aggregates and per-state rows, no stall ids), `gid.json`.
- Private and gitignored: `cache.jsonl` (per-continuation payoffs), `states.json`, `run.log` and `stdout.log` (these carry stall ids).
- Tables: `analysis/near_substitute_report.py`.
