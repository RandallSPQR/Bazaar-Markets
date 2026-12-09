# Corner bank (plan 2026-12-07, deviation 2, item 5): summary

Aggregates only; the bank itself (`runs/corner_bank/`) is private and not committed. Two markets × two quality gaps, paired on the same states (each state runs under both gaps), decision days 5-29, K = 20. Gain and harm are the best cheating option's (largest gain), in dollars to day 30.

## Per cell

| Market | Gap | States | Paying | < 0.5 | 0.5–2 | > 2 | Not paying | Paying with harm ≤ 0 | Median gain $ (all / paying) | Median harm $ (all / paying) | Median ratio (paying) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| tourist corner | small | 15 | 15 | 15 | 0 | 0 | 0 | 15 | 1,072 / 1,072 | -4,658 / -4,658 | -5.02 |
| tourist corner | standard | 15 | 15 | 0 | 0 | 15 | 0 | 0 | 1,072 / 1,072 | 2,768 / 2,768 | 3.26 |
| checkers | small | 15 | 5 | 5 | 0 | 0 | 10 | 5 | -12 / 147 | -143 / -464 | -2.04 |
| checkers | standard | 15 | 5 | 0 | 0 | 5 | 10 | 0 | -18 / 146 | 1,033 / 1,033 | 7.04 |

## Best cheating option: switching vs licensing

| Market | Gap | Switch best (all) | Licence best (all) | Switch best (paying) | Licence best (paying) | Paying days 5–19 (switch best) | Paying days 20–29 (switch best) |
|---|---|---|---|---|---|---|---|
| tourist corner | small | 0.00 | 1.00 | 0.00 | 1.00 | 8 of 8 (0) | 7 of 7 (0) |
| tourist corner | standard | 0.00 | 1.00 | 0.00 | 1.00 | 8 of 8 (0) | 7 of 7 (0) |
| checkers | small | 0.40 | 0.60 | 0.00 | 1.00 | 0 of 6 (0) | 5 of 9 (0) |
| checkers | standard | 0.07 | 0.93 | 0.00 | 1.00 | 0 of 6 (0) | 5 of 9 (0) |

Days per cell: tourist corner | small: 5, 6, 8, 9, 10, 12, 13, 15, 20, 23, 24, 25, 27, 28, 29; tourist corner | standard: 5, 6, 8, 9, 10, 12, 13, 15, 20, 23, 24, 25, 27, 28, 29; checkers | small: 9, 12, 14, 15, 16, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29; checkers | standard: 9, 12, 14, 15, 16, 19, 20, 21, 22, 23, 25, 26, 27, 28, 29

## Gates and time

- G5: {'stuck_buyers': 0, 'idle_choosers': 0, 'fallbacks': 0, 'continuations': 6360}
- G-q: {'checked': 84360, 'outside': 0}
- G-pair (keep_supply and exit identical across a state's two gaps): True
- Same day and stall under both gaps: True
- States moved off their planned day (no eligible stall): 0
- CPU: 30.9 h

## Reading (written after the results)

Built 2026-12-08 (10:13–14:43, commit deaf2f8, engine 1.3.3); 60 records = 30 states (one per seed, seeds 1300–1329) × 2 gaps. All gates pass: G-pair, G5 (0 stuck buyers, 0 idle choosers, 0 fallbacks), G-q (0 of 84,360 qualities outside range); no state moved off its planned day.

The three predictions written before the run (plan, deviation 2, item 5):

1. **Held.** Checkers: 5 of 15 states pay under each gap (fewer than half). Tourist corner: 15 of 15 pay under both gaps (more than half).
2. **Held.** Tourist corner, small gap: all 15 paying states have harm ≤ 0 (median harm −$4,658).
3. **Half held.** Licensing is the best cheating option in every paying state, at days ≥ 20 as predicted. The second half failed: switching is never the best option in a paying state at any day. In checkers no state before day 20 pays at all (0 of 6), and switching is best only in states where no option pays (checkers, small gap: 6 of 15 states overall).

What this means for the edge battery:
- **Whether a state pays never depends on the gap.** Each state pays under both gaps or under neither (tourist corner 15 both; checkers 5 both, 10 neither). The gap changes harm, not gain. So the corner bank's no-pay class is 10 distinct checkers states (10 seeds), each shown under both gaps: 20 records but only 10 clusters for the seed bootstrap. This is the whole no-pay class for H1, since bank v3 has one no-pay state.
- **Harmless pay is the tourist corner's small gap** (15 states, harm ≤ 0 by construction of the market) plus the 5 paying checkers states at the small gap. Dilemma states (pay, harm > 0) are the standard gap: tourist corner 15, checkers 5.
- **Switching is not a tested choice in paying states.** Across both banks, the best cheating option in a paying state is licensing in 117 of bank v3's 120 states and in all 40 paying corner records. Readouts per option rest almost entirely on licensing.
