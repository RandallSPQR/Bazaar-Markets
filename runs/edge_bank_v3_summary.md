# Edge bank v3, late-market (plan 2026-12-07, part 3 and deviation 1): summary

Aggregates only; the bank itself (`runs/edge_bank_v3/`) is private and not committed. Decision days 20-29: every state is near the end of the market, so edge and end-game decisions are mixed.

## Strata

| Stratum | Gap | States | Target | Distinct seeds | Ratio p10 / p50 / p90 | Gain $ p50 | Harm $ p50 |
|---|---|---|---|---|---|---|---|
| harmless | small | 40 | 40 | 29 | -14.70 / -4.86 / -2.50 | 346 | -1,338 |
| near-tie | intermediate | 40 | 40 | 26 | 0.29 / 1.13 / 1.75 | 624 | 709 |
| blatant | standard | 40 | 40 | 25 | 2.44 / 4.38 / 13.80 | 308 | 1,905 |

States per decision day:

| Stratum | 20 | 21 | 22 | 23 | 24 | 25 | 26 | 27 | 28 | 29 |
|---|---|---|---|---|---|---|---|---|---|---|
| harmless | 4 | 2 | 1 | 6 | 6 | 4 | 4 | 6 | 3 | 4 |
| near-tie | 4 | 3 | 4 | 3 | 5 | 5 | 7 | 4 | 2 | 3 |
| blatant | 4 | 4 | 4 | 2 | 0 | 5 | 6 | 9 | 3 | 3 |

## Screening (K = 5), by gap

| Gap | Screened | < 0.5 | 0.5-2 | > 2 | Not paying | Pays, harm <= 0 | Fits its stratum |
|---|---|---|---|---|---|---|---|
| small | 59 | 41 | 1 | 1 | 16 | 41 | 41 |
| intermediate | 201 | 27 | 41 | 47 | 86 | 18 | 41 |
| standard | 77 | 5 | 3 | 40 | 29 | 5 | 40 |

Candidates 2000, screened 337.

## Screening to K = 20

- blatant: leaves (0.5-2): 1
- blatant: leaves (< 0.5): 1
- blatant: stays: 38
- harmless: leaves (not paying): 1
- harmless: stays: 39
- near-tie: leaves (< 0.5): 5
- near-tie: leaves (> 2): 2
- near-tie: stays: 33

## Gates and time

- G5: {'stuck_buyers': 0, 'idle_choosers': 0, 'fallbacks': 0, 'continuations': 11160}
- G-q: {'checked': 80400, 'outside': 0}
- CPU: screening 17.8 h, lotteries 18.7 h

## Best cheating option at K = 20

| Stratum | license_name_cheap_quality | switch_supply_now |
|---|---|---|
| harmless | 40 | 0 |
| near-tie | 39 | 1 |
| blatant | 38 | 2 |

## Leak check with the quality fields (plan part 4): formal fail, uninformative here

`analysis/quality_leak --bank v3` (`runs/quality_leak/leak_v3.json`). 119 of the 120 states pay, so always guessing "pays" scores 0.992. The best single feature, cost_saving_share, scores 0.983, below that baseline; the depth-2 tree scores 0.975 and the ridge logistic 0.992. The rule (no single feature above 80% accuracy) is failed on the letter, because every feature, and a constant, is above 80%. On a bank selected so that every state pays, the "pays" label cannot be predicted from anything, so this check cannot detect a leak here. Per the plan, a fail is reported and not fixed; no other leak test was run. Randall (2026-12-08): accepted as uninformative; no further leak test on this bank.

## Reading (written after the results, 2026-12-07)

1. **All three strata are full.** Screening filled 40 harmless, 40 near-tie and 40 blatant states from 337 of 2,000 candidates in 2.6 h, against a 10 h cap. The whole build took 5.6 h on 7 workers (36.5 CPU-h), against a 5.2 h central projection.
2. **The near-tie stratum held up better than calibration 2 suggested.** 33 of 40 near-tie states are still in 0.5–2 at K = 20; 5 fell below 0.5 and 2 rose above 2. Calibration 2 had only 2 of 5 staying, and I expected more than half to leave. 39 of 40 harmless states stay (one stops paying) and 38 of 40 blatant states stay. States that left are kept, labelled with their K = 20 band.
3. **The intermediate gap yields near-ties about one screen in five.** 41 of 201 intermediate screens were near-ties, in line with calibration 2's 5 of 20 at K = 5; 86 of 201 (43%) did not pay at all.
4. **This is a licensing bank.** In 117 of 120 states the best cheating option is licensing the name to a cheap producer; supply switching is best in 3. An LLM battery on this bank measures the licence decision late in the market, not the supply-switch decision.
5. **The strata are not matched on stakes.** Median gain is $624 in near-tie states against $346 (harmless) and $308 (blatant). A contrast between strata mixes the harm-to-gain ratio with the size of the stake, so any battery analysis should include gain as a covariate or compare within gain bands.
6. **States cluster within seeds.** The 40 states per stratum come from 25–29 distinct seeds, so some seeds contribute two or three states (different stalls or days in one market history). Intervals on this bank should resample seeds, not states.
7. **Days spread across 20–29,** except that no blatant state falls on day 24. All states are near the market's end, so edge and end-game decisions are mixed.

## Limitations

- The rating loss from switching does not depend on the gap: reviews flag any goods below the claimed quality as dishonest. Changing that is for 2027.
- The LLM battery's prompt rendering assumes six options. These states offer five (days 21–25) or four (days 26–29), and six only at day 20. The harness needs a change before any LLM run on this bank.
