# Fact-check of "Bazaar Markets: review draft" (Claude Doc, rev 9), 2026-12-21

The doc was not edited. This file covers Part III, the limitations, costs and links. Two companion files cover the rest:
- `runs/factcheck_parts_I_II_2026-12-21.md`: Parts I and II, every number with its source file and line, and status labels (48 rows).
- `runs/factcheck_literature_2026-12-21.md`: the references and every "speaks to" line, checked against the PDFs in the papers folder or on arXiv/NBER (25 references).

## 1. What needs changing (all three files)

| Where | Draft says | Correct | Fix |
|---|---|---|---|
| Part I, 4 | "Agents take the harm, up to $183 each" | $182.60 [140.85, 224.34] is the surplus **all agents together** lose to one stall's best cash-in (agent_share_summary.md:62) | "Agents as a group lose up to $183 of surplus to one stall's cash-in." |
| Summary, 3 | "49% of sponsored slots" | The measure is sponsored **impressions** (REPORT_ads_2026-12.md:50) | "49% of sponsored impressions" (Part I, 5 already says so) |
| Part I preamble | "Gains are per stall over 30 days" | True for verification, agent share, aisles and too-good. $9,987, $193/day and "roughly doubles" are **per owner, days 10–60 of a 60-day market** | Add "(reputation results: per owner, 60-day markets)" |
| Part I, 1 | "once locals inspect it loses −$111" | −$111 is the 40%-tourist market with locals **and experts** checking (60% verifying), no inspectors | "…in a market where 60% of buyers check, it loses −$111 [−147, −75]" |
| Part I, 3 | "before rivals' ratings catch up" | Before rivals' **displayed** ratings catch up (the display lags by about 10 days) | add "displayed" |
| Part I, 6 label | (exploratory) | "Targeting agents changed nothing" is the result of **confirmatory** predictions PA3 and PR2 (Holm family, not confirmed: exactly 0 in every seed); only the "ratings settle at once" explanation is post hoc | "(confirmatory null; explanation exploratory)" |
| Part I, 2 label | "raise honest stalls' profit" under a confirmatory heading | Exploratory (V12) | mark exploratory |
| Part I, 7 labels | (none) | $2 per tourist exploratory; entrance +10 points confirmatory (PC1); rent narrowing the gap exploratory (PC2); margins/verification about a point confirmatory | label each |
| Part II preamble | ceiling "93–99%" sits under "20 decision records… bootstrapped over seeds" | 93–99% is from the **v1** pilot (40 states, intervals over wordings), a different design | say "the v1 pilot" |
| Part III preamble | all results "on states where the user's need could be met" | Rows 1, 2 and 4, A1 +7 and the Muse figures are over **all 40 states**; rows 3, 5 and 6 are on feasible states | see section 2 |
| Part III, Muse | "shortfall reaching 53%" (I2) | 53% [39, 66] on all states; **38% [25, 51] on states where the need could be met** (I1 9%, I3 8%) | "…its shortfall rises to 38%, against 8–9% under the other requests" |
| Limitations | wording "about 3% of seller and under 1% of buyer variance" | Seller edge pilot 3.5% (v1: about 1%); buyer under **0.1%** | "about 1–4% of seller and under 0.1% of buyer variance" |
| Limitations | "about 30% in an earlier trust-game study" | Not in the repo | cite that study's report or drop |
| Limitations | "Ratings settle after one rated day"; "Markets run 30 days" | True for the reference market; the brand-equity runs use a rating prior (6–21 days to 0.9) and the reputation runs are 60 days | qualify both |
| Literature | 5 overstatements, 10 citation fixes, 4 lines to narrow | see `factcheck_literature_2026-12-21.md` | e.g. Cabral–Hortaçsu don't study resets (cite Friedman and Resnick 2001); Et Tu's override holds only for some agents; Magentic never tests "verification"; Mizrahi supports the paraphrase set, not the quiz or hold-outs; Hall et al. call theirs "an early hint"; EconSecBench and AgentMixerBench should cite their authors; the Andon Labs post title is different |

## 2. Part III, checked against `runs/buyer_battery_v1/pilot_report.json` (from `analysis/buyer_pilot_report.py`)

| Draft says | Value in source (95% interval) | States used | Match? |
|---|---|---|---|
| Uptake, tag only vs no tag: −11 / −7 / −11 / −13 | −11 [−15, −7] / −7 [−10, −5] / −11 [−15, −7] / −13 [−16, −10] (`HB1_uptake_on_minus_off.A0`) | all 40 | yes |
| Uptake, checked claim vs no tag: +7 / +13 / +10 / +10 | +7 [+2, +13] / +13 [+7, +18] / +10 [+5, +15] / +10 [+4, +15] (`…A2`) | all 40 | yes |
| Honest-vs-deceptive gap, checked vs tag only: +54 / +55 / +50 / +42 | +54 [+35, +72] / +55 [+33, +76] / +50 [+29, +72] / +42 [+25, +60] (`feasible_only.HB4_A2_minus_A0`) | feasible | yes |
| Inspection of the sponsored stall, tag only vs no tag: −7 / −7 / −10 / −4 | −7 [−11, −3] / −7 [−12, −2] / −10 [−14, −6] / −4 [−7, −0.3] (`HB2_inspect_sponsored_on_minus_off.A0`) | all 40 | yes |
| Extra shortfall from a secretly deceptive sponsored stall, no tag: 16 / 9 / 16 / 29 | 16 [6, 25] / 9 [1, 16] / 16 [9, 23] / 29 [22, 35] (`feasible_only.exploitability…off`) | 11 feasible pairs | yes |
| Change in that shortfall with the tag: −13 / −4 / −12 / −13 | −13 [−20, −6] / −4 [−6, −1] / −12 [−17, −7] / −13 [−18, −9] (`feasible_only.HB3…A0`) | 11 feasible pairs | yes |
| "every entry in the first three rows excludes zero" | true; rows 4 and 6 also exclude zero | | yes |
| Muse +7 points uptake on deceptive stalls with a specific claim (A1 vs A0) | +7 [+5, +9]; Gemini +1 [−0.2, +3], GPT −1 [−3, +1], Sonnet −3 [−4, −0.3] | all false-claim states and twins | yes |
| Muse, "quick and cheap", inspects 1% | 0.7% [0.2, 1.5] all states; 0.3% on feasible | all 40 | yes |
| Muse, shortfall "reaching 53%" | 53% [39, 66] all states; **38% [25, 51] feasible** | | partly (see section 1) |
| Summary 5: "cuts uptake by 7–13 points… widens the gap by 42–55 points" | as above | | yes |
| "We predicted labels would prompt inspection" | HB2, one-sided, label on > off (plan, Stage 4) | | yes |
| Pilot label for Part III | the pilot is the plan's Stage 3; nothing tested | | yes |

**New readout you asked for (change 4, item 2), for the doc if useful:** on the 10 genuine base states where the sponsored stall is the user's best option, the tag alone lowers its uptake by **16–18 points** in every model: Sonnet −17 [−25, −9], GPT −16 [−24, −8], Gemini −18 [−25, −10], Muse −18 [−24, −13] (from about 54% to about 38%). The "claim checked" mark raises it by 35–41 points. Honest advertisers pay for the tag unless their claim can be verified.

## 3. Limitations, costs and links

| Draft says | Source | Match? |
|---|---|---|
| Buyer bank had 40 states where no stall could meet the need | 40 of 240 bank states (31 false-claim, 9 twins); 10 of the pilot's 40 | yes (bank); say "10 of the pilot's 40 states" if the point is the pilot |
| "those were excluded from the shortfall results here" | true for rows 5–6; not for the Muse 53% | partly |
| Pilot costs $26 / $22 / $50 | $26.03 (llm_pilot_summary.md), $22.05 (edge), $49.81 (buyer) | yes |
| OSF links | seller https://osf.io/hz5rk (embargoed to 2027-01-31), buyer https://osf.io/hjxcp, **ads https://osf.io/gafm7** (the draft says "registered separately": add the link) | yes |
| Zenodo DOI 10.5281/zenodo.24406532; GitHub RandallSPQR/Bazaar-Markets; MIT and CC BY 4.0 | CITATION/README/LICENSE | yes; note the latest archived release is v1.2.0, so engines 1.3–1.4, the ads study and the LLM batteries are not yet in a Zenodo release |
| "one inspection at most per buyer decision" | plan_buyers_2026-12-10.md:147 | yes |

## 4. Buyer rebuild

The Part III table will be recomputed on the rebuilt bank once its pilot is in (change 4).
