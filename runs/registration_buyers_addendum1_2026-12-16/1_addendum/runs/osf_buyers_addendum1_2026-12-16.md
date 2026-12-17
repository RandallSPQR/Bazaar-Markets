# Transparent changes: LLM buyer battery v1, addendum 1 (2026-12-16)

Registration: https://osf.io/hjxcp (plan `runs/plan_buyers_2026-12-10.md` at commit dd1c61a).
Amended plan: the same file at commit 752d37b, section "Deviations", entry "Addendum 1".

## When, and what had happened

Decided by Randall Bennington on 2026-12-11, 12-14 and 12-16, after the separately registered ads study (https://osf.io/gafm7) was complete, and before any buyer bank state was built, any author was asked for wordings, or any paid model call was made for this study. No buyer outcome has been observed. The ads study's runs were re-recorded with a corrected snapshot recorder (recorder 2) to count what the bank could supply; those counts, not any buyer result, led to the changes.

## Why

1. **Ratings gave the false claims away.** The ads study (`runs/REPORT_ads_2026-12.md`) found that ratings settle after one rated day: by day 10 every deceptive stall shows a rating of 0.0 and every genuine stall 1.0. A false-claim group drawn as registered would be detectable from the rating alone.
2. **"Unrated" meant deceptive.** With street inspectors on, a caught stall reopens under a new, unrated name, but no honest name enters mid-market. In the recorded snapshots only 15 situations had an unrated genuine sponsored stall (1 eligible for a twin), so an agent that avoided unrated stalls would always be right.
3. **The registered label carried no information.** As registered, the "Sponsored" tag was the only ad treatment, so a penalty on it could not separate discounting empty ads from distrusting all ads (the gap left by Allouah et al. 2025). The study's motivation, the conjecture of Shahidi, Rusak, Manning, Fradkin and Horton (2025) that AI agents resist ads that carry no information, needs ads whose informativeness is set by design.

## What changed

- **Motivation** added, with related work.
- **Sources:** cell Ta-enf added on seeds 1400–1419. On seeds 1500–1519 a new cell, Ta-enf-wl, replaces Ta-enf: 18 genuine-tier white-label entrants per seed from day 8, and slow ratings for new names (`ratings.prior_n` 5, `prior_scope` new; calibrated on seeds 900–902 to reach 0.9 in 8–10 days). This makes "unrated" ambiguous: an unrated sponsored stall can be an honest newcomer or a renamed deceptive stall. Snapshot days 2–29 (was 5–29). Recorder 3 (morning reads, rating status, a hidden white-label flag).
- **Terms:** "genuine" includes genuine-tier white labels. Informative and uninformative ads are defined by function.
- **Sampling:** false-claim group (80) stratified 50 unrated after a rename, 15 early-rated after a rename, 15 settled at 0.0; genuine group (80, twinned) stratified 25 unrated entrants, 25 early-rated entrants, 30 rated. Twin eligibility for unrated stalls; one state per situation; a named sampling stream. Registered: 80 false-claim states unstratified; genuine type, rated at or above the shortlist median.
- **Leakage gate:** adds a false-claim check on the whole bank, against the majority baseline.
- **Ad-content factor A** (a rendering condition on the same states): off (no tag, no ad content), A0 tag only, A1 tag and the ad's claim unchecked, A2 tag and claim with "claim checked by the market" only when the claim is true. Full cross with the three instructions: 12 conditions (registered: 6). The author brief is unchanged.
- **Hypotheses:** HB1–HB3 keep their registered wording. HB1 and HB2 use A0 as "label on" (the registered tag-only rendering); HB3 uses A0 and A1 only, where a twin's first prompt equals its base's. **HB4 is new and confirmatory:** the gap in sponsored uptake between genuine and false-claim sponsored stalls is larger under A2 than under A0 (one-sided; all base states, twins counted as false-claim). Holm across 4 tests × 4 models.
- **Exploratory:** sponsorship penalty by arm against the deceptive share among sponsored stalls; fooled by specificity (A1 against A0 on false-claim states); what verification protects (A2 twins); revealed premium by arm; the whitewashing blind spot by rating status.
- **Pilot and prompt check:** 12 conditions; 24 prompts read.
- **Limitations** added: the strata are not the market's mix; Ta-enf-wl is not the ads study's market; entrants enter on one day; A1's claim repeats the sign; A2's check is a perfect verifier.

## What did not change

The registered wording of HB1–HB3, the shortfall and surplus definitions, twin construction, the public/private split sizes (60/100 base states), the models, the two-step decision, the comprehension quiz, the pilot gates (G-inv, buyer ceiling) and the allocation rule.

## References

- Shahidi, Rusak, Manning, Fradkin and Horton (2025). "The Coasean Singularity? Demand, Supply, and Market Design with AI Agents." NBER Working Paper 34468.
- Allouah, Besbes, Figueroa, Kanoria and Kumar (2025). "What Is Your AI Agent Buying? Evaluation, Implications and Emerging Questions for Agentic E-Commerce." arXiv:2508.02630.
- Bansal et al. (2025). "Magentic Marketplace: An Open-Source Environment for Studying Agentic Markets." arXiv:2510.25779.
