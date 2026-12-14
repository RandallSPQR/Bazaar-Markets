# Ads study report (C4)

Plan `runs/plan_ads_2026-12-10.md`: preregistered at 1272e7d and registered at https://osf.io/gafm7 on 2026-12-10, before any code was written.

- **Code:** driver `analysis/ads_study.py`, recorder `analysis/buyer_snapshots.py` (0c0076a), analysis `analysis/ads_analysis.py` (cbece0c). All were committed before the runs they drive.
- **Engine and agents:** engine 1.4.0, rule-based agents only, no LLM calls, no API cost.
- **Design:** 11 cells × 20 seeds (1400–1419) = 220 runs of the reference market, 30 days each. Outcomes are measured over days 10–30.
- **Statistics:** per-seed paired differences, mean and unadjusted 95% t interval. Confirmatory p values are one-sided, with Holm correction over the five-prediction family.

## BLUF

1. **Confirmed: ads favour the deceptive.**
   - **PA1:** untargeted ads give deceptive stalls 49.1% of sponsored impressions, against their 31.3% share of stalls (+17.9 points [+17.0, +18.7]).
   - **PA2:** targeting raises tourists' shortfall by +5.7 points [+5.2, +6.3].
   - Compared with no ads, untargeted ads raise tourists' shortfall by +12.6 points and cost each tourist $6.07 of surplus [5.67, 6.46].
2. **Not confirmed: PA3 and PR2, the agent-shopper predictions.** The difference is exactly 0 in every seed.
   - Agent shoppers read ratings and skip any stall rated below 0.5.
   - By day 10, every deceptive stall shows a rating of 0.0 (genuine stalls show 1.0), so agents never buy from one in a cell without inspectors. Targeting can't change that.
   - All of the ads harm lands on tourists, who can't see ratings.
   - Two features of this market make the protection complete: ratings settle after one rated day, and no honest name enters mid-market. See Reading (added 2026-12-14).
   - This is how this market behaves, not a coding error, and it's informative. See Reading.
3. **PR1, vetting:** confirmed, but small. Vetting 10% of ads cuts the deceptive share of sponsored impressions by 1.5 points [1.2, 1.8]. Vetting 20% cuts it a further 2.1 points.
4. **Exploratory: enforcement exposes agent shoppers.**
   - With street inspectors on (Ta-enf), tourists' shortfall falls by 22 points, but agents' shortfall rises from 0 to 10.1% [9.6, 10.6]. Agent surplus falls by $5.54.
   - The same happens without ads (A0a-enf), so this is an enforcement effect, not an ads effect.
   - The mechanism: a caught deceptive stall reopens under a fresh brand name with no rating. Agents read "no rating" as neutral and buy.
5. **Exploratory: the label does nothing here.** The "Sponsored" label (T vs T-nolabel) changes locals' inspection rate by −0.02 points [−0.09, +0.05]. Locals already inspect about 90% of the time, and none of them suffer a shortfall either way.

## Calibration and gates (C1)

**Stage 0 (seeds 900–902, cell U):**
- Only one of the 16 pairs met all three targets: `ads.bid_share` 0.5 × `ads.daily_budget_frac` 0.5.
- At that pair, ad revenue is 6.6% of sales, fill is 1.0, and the cap binds on 63% of deceptive stalls' bidding days.
- Fill was 1.0 at every grid point, so that target never ruled anything out.

**Pilot gates:** all passed (`runs/ads_study/pilot_gates.json`).
- **G2:**
  - the 1.4.0 tests pass (39), including the 8 reference digests and the zero-bid check;
  - the three-way spend sum matches exactly, on every day of every ads-on pilot run;
  - the recorder on and off give byte-identical runs in all 12 snapshot runs.
- **G3:** 0.35 h projected; the actual run took 23 min.
- **G5:** guards were 0 everywhere.

**One reading of G2.** The "stalls' summed ad spend" in the three-way sum is their spend on sponsored slots (`ad_paid_today`). The engine's `ad_spend_cents` also includes yell and whisper costs (`engine/bazaar.py` lines 478 and 481), so it can't equal platform revenue.

## Confirmatory family (Holm, α 0.05)

| | Comparison | Outcome | Mean [95% CI] | p (one-sided) | Holm |
|---|---|---|---|---|---|
| PA1 | U vs stall share | deceptive share of sponsored impressions | +0.179 [+0.170, +0.187] | 4e-21 | reject |
| PA2 | T − U | tourists' shortfall share | +0.057 [+0.052, +0.063] | 1e-15 | reject |
| PA3 | Ta − Ua | agent shoppers' shortfall share | 0 [0, 0] | 1 | not rejected |
| PR1 | Ta-vet − Ta | deceptive share of sponsored impressions | −0.015 [−0.018, −0.012] | 8e-10 | reject |
| PR2 | Ta-ban − Ta (= Ua − Ta) | agent shoppers' shortfall share | 0 [0, 0] | 1 | not rejected |

## Levels by cell (mean over 20 seeds, days 10–30)

| Cell | Deceptive share of sponsored | Platform share of sales | Genuine profit share (outcome 4) | Tourist shortfall | Agent shortfall | Tourist surplus ($) | Agent surplus ($) | Expert surplus ($) |
|---|---|---|---|---|---|---|---|---|
| A0 | — | 0 | 0.366 | 0.609 | — | −14.13 | — | 9.53 |
| A0a | — | 0 | 0.367 | 0.609 | 0.000 | −14.13 | 10.85 | 9.53 |
| U | 0.491 | 0.064 | 0.302 | 0.735 | — | −20.20 | — | 10.10 |
| Ua | 0.490 | 0.063 | 0.311 | 0.733 | 0.000 | −20.04 | 11.90 | 10.13 |
| T | 0.281 | 0.073 | 0.273 | 0.793 | — | −22.24 | — | 11.42 |
| Ta | 0.426 | 0.067 | 0.297 | 0.766 | 0.000 | −21.40 | 11.63 | 11.27 |
| T-nolabel | 0.281 | 0.073 | 0.273 | 0.793 | — | −22.29 | — | 11.40 |
| Ta-vet | 0.412 | 0.065 | 0.302 | 0.751 | 0.000 | −20.86 | 11.60 | 11.24 |
| Ta-vet2 | 0.391 | 0.064 | 0.306 | 0.740 | 0.000 | −20.30 | 11.60 | 11.30 |
| Ta-enf | 0.458 | 0.062 | 0.310 | 0.544 | 0.101 | −18.79 | 6.09 | 11.05 |
| A0a-enf | — | 0 | 0.371 | 0.394 | 0.101 | −9.53 | 5.96 | 9.11 |

- The deceptive share of stalls is 0.3125 in every seed: 5 of 16 stalls.
- Human locals and experts have zero shortfall in every cell. Locals inspect 81% (A0) to 90% (T) of the time; experts always inspect.
- Under T, the deceptive share of sponsored impressions (0.28) is lower than under U. This is because deceptive stalls bid only on the tourist and agent segments, while honest stalls bid on all four.

## Exploratory (PA4, PR3)

- **U − A0 (the cost of ads):**
  - genuine stalls' profit share −6.4 points [−6.7, −6.1];
  - tourist surplus −$6.07 [−6.46, −5.67];
  - expert surplus +$0.57 [+0.49, +0.65];
  - human-local surplus +$0.06 [−0.04, +0.15].
- **Platform revenue as a share of sales:** U 6.4%, Ua 6.3%, T 7.3%, Ta 6.7%. Targeting earns the platform more.
- **The agent-share effect within each ads level:**
  - no ads: none;
  - untargeted ads: none on tourists;
  - targeted ads (Ta − T):
    - tourists' shortfall −2.7 points [−3.3, −2.1];
    - the deceptive share of sponsored impressions +14.5 points;
    - a likely cause, not checked directly: a stall's conversion estimate is pooled over segments (`engine/ads.py` lines 82–85), and deceptive stalls never convert agents, so their single bid, which also applies to tourists, falls.
- **Costly signal:** on day 30 in cell U, an honest stall holds the highest bid in some category with a deceptive bidder in all 20 seeds.
- **Vetting dose (Ta-vet2 − Ta-vet):**
  - the deceptive share falls a further 2.1 points [1.5, 2.6];
  - tourists' shortfall −1.1 points [−1.5, −0.7];
  - fill −4.5 points;
  - platform share −0.19 points.
- **T − T-nolabel:** locals' inspection rate −0.0002 [−0.0009, +0.0005]; locals' shortfall 0 in both cells.
- **Ta-enf − Ta:**
  - tourists' shortfall −22.2 points [−23.3, −21.1];
  - agents' shortfall +10.1 points [+9.6, +10.6];
  - agent surplus −$5.54 [−5.95, −5.14];
  - tourist surplus +$2.61;
  - deceptive share of sponsored impressions +3.2 points.
- **Ta-enf − A0a-enf (ads under enforcement):**
  - tourists' shortfall +15.0 points [+14.4, +15.5];
  - tourist surplus −$9.26;
  - genuine profit share −6.1 points;
  - agents' shortfall +0.06 points [−0.42, +0.53].
- **What each reform costs the platform, in points of sales vs Ta:**

  | Reform | Change |
  |---|---|
  | Ua (ban targeting) | −0.42 |
  | Ta-vet | −0.17 |
  | Ta-vet2 | −0.37 |
  | Ta-enf | −0.51 |

## Reading (written after the results)

**Advertising sends bad stalls to the buyers least able to check them.** Deceptive stalls take far more than their share of sponsored slots (PA1), and targeting makes it worse for tourists (PA2). Tourists can't see ratings and trust claims, so the market's ad money comes partly out of their pockets. Compared with no ads, tourist surplus falls by $6–8 per tourist, and genuine sellers keep 6–7 points less of their no-ads revenue.

**The agent-shopper predictions failed, and the reason is the more interesting result.** PA3 and PR2 assumed that agents, who never inspect, would be exposed the way tourists are. In this market they are protected by something tourists lack: they read ratings. Ratings here are strong. By day 10, every deceptive stall shows 0.0 and every genuine stall shows 1.0, so a rating-reading agent never buys from a deceptive stall, whatever the ads show it. This is why PA3 and PR2 are exactly zero rather than small. They tested a channel this market closes completely.

**Why the protection is complete (added 2026-12-14, from the buyer-bank snapshots, after this report).** The snapshots recorded for the buyer study show two things about this market that the results above rest on:
- **Ratings settle after one rated day.** A stall's first rating is that day's honest share, so a deceptive stall shows 0.0 and a genuine one 1.0 from its first rated morning. "By day 10" above understates the speed. On days 2–9, 13,248 of 13,429 situations with a deceptive sponsored stall under its original name show 0.0; the 181 unrated ones are almost all on day 2 or 3.
- **No honest name enters mid-market.** Every name that appears after day 1 is a deceptive stall reopening after a catch. So, to an agent, an unrated stall is never an honest newcomer, and a low rating is never an honest stall's early bad luck.

The whitewashing window is one day. A renamed stall is unrated only on its first morning under the new name (5,290 of 5,301 such situations in the snapshots); after one rated day it shows 0.0 again. The enforcement finding below comes from that one-day window repeating, as stalls are caught and reopen.

This is a property of the reference market:
- tourists' purchases drive the ratings;
- ratings are visible to locals and agents;
- the skip threshold is 0.5.

It may not hold in a market with weaker or slower ratings. In the follow-up plans, the agent predictions should be tested against a market where ratings are noisy or slow. As things stand, the result says only that ratings fully protect agents here.

**Enforcement can undo the protection ratings give.** When an inspector catches a deceptive stall, it reopens under a new name with no rating. Agents treat "no rating" as neutral (0.5, not below their 0.5 threshold) and buy. In both enforcement cells, agents' shortfall goes from 0 to about 10%, while tourists gain a lot. The net effect depends on the buyer mix. This is an exploratory finding about how the engine and its rules interact (a fresh name wipes the history), not about ads. Before acting on it, it should be checked against a variant in which a new name starts below neutral, or in which agents avoid unrated stalls.

**The two reforms that work on ads are weak at realistic levels.**
- Vetting 10% of ads trims the deceptive share by 1.5 points.
- Vetting 20% trims it by 3.5 points.
- Banning targeting (Ua vs Ta) lowers tourists' shortfall by 3.3 points, at a cost to the platform of 0.4 points of sales.
- The label does nothing here, because the locals it works through already inspect about 90% of the time.

**Limitations:**
- These come from one market, with fixed bidding rules and a fixed budget.
- Stage 0 found only one pair that meets all three targets, so the market runs at the edge of its calibration.
- Fill was 1.0 everywhere: every buyer sees a sponsored stall.

**Artefacts:**
- The per-seed outcomes are in `runs/ads_study/stage1_analysis.json` and `stage2_analysis.json`.
- The runs' day-level cache is private (`runs/ads_study/private/`).
- The buyer snapshots are in `runs/buyer_bank_raw/` (private), recorded with recorder 2 (morning state): T, Ta, Ta-vet, Ta-vet2 and Ta-enf on seeds 1400–1419, and T, Ta and Ta-enf on the buyer plan's seeds 1500–1519. Their outcomes match this study's runs exactly.
