# Transparent changes 3 and 4 to the buyer study (https://osf.io/hjxcp)

Both changes were decided after the pilot (public split) and before any main-run call or any use of the private split. Hypotheses HB1–HB4 are unchanged in wording. The first pilot is analysed as registered, on the original bank.

## Change 3 (decided 2026-12-20 and 2026-12-21): step 2 no longer sends back the model's reply

**What happened.** In the pilot, Anthropic's API blocked 159 of Claude Sonnet 5.5's 1,728 distinct step-2 calls (197 of 2,243 step-2 draws; 4.1% of its draws). Each blocked reply stopped with `stop_reason` "refusal", category `reasoning_extraction`, and both format retries were blocked the same way. Step 1 had no blocked replies, and the other three models had none. The invalid-reply gate (at most 10% per model) passed. But the blocked replies cluster where the inspection had just shown an inflated claim, and an invalid reply is scored as the worst option, so Sonnet's step-2 results would be biased exactly where the study looks.

**Cause.** Anthropic's documentation defines this category as a request that asks the model to reproduce its internal reasoning, and names earlier assistant turns that show reasoning as a trigger. Sonnet writes a paragraph of reasoning before its JSON, and step 2 sent that whole reply back as the model's earlier turn.

**Change (main run, all four models).** In step 2 the model's earlier turn is its step-1 action in canonical form, `{"action": "inspect", "stall": "<label>"}`. Everything else the agent sees is unchanged: every fact, the stall list, its own choice and the inspection result. It applies to all four models so the condition is identical across them.

**Check** (pilot states, $0.62). The 159 blocked calls and 159 accepted calls matched by state and wording were sent again under the new history:

| | First attempt blocked | Still blocked after retries |
|---|---|---|
| Blocked in the pilot (159) | 10 (pilot: 159) | 1 (pilot: 159) |
| Accepted in the pilot (159) | 11 (pilot: 12) | 4 (pilot: 0) |

The old history caused the concentrated blocking. About 7% of first attempts are still blocked under either history; we expect roughly 2–3% of Sonnet's step-2 calls to stay invalid in the main run, against 9.2% in the pilot. Of the 155 matched accepted calls answered both times, 19 chose a different stall; this includes ordinary re-sampling.

**Blocked replies resent fresh.** A format retry sent the blocked partial reply back as the model's earlier turn, which can be blocked again. In the main run a blocked reply is resent as the same request instead, within the same limit of three attempts. Other invalid replies keep the registered format retry.

**Execution (no design change).** The one provider without a batch API (Meta, Muse Spark) may send up to 8 calls at once. Every call's worst-case cost is reserved against the run and day spending caps before it is sent.

## Change 4 (decided 2026-12-21): every state can be served; an exploratory decline stratum

**What happened.** The pilot report found that 40 of the bank's 240 states had no stall that meets the buyer's need within budget (31 false-claim states and 9 twins). Every purchase there falls short whatever the agent does, which inflates shortfall and exploitability.

**Change: bank v2.** The bank is rebuilt from the same recorded snapshots. A situation enters the registered strata only if some stall other than the sponsored one meets the need within budget, so every base and its twin can be served. Strata, sizes, draw streams, the twin rule, the split, the pilot sizes and the leakage checks are otherwise unchanged. Result: 240 registered states, every stratum full, all passing the rule. G-leak passes: for sponsored-is-best, the worst single field reaches 0.750 against a 0.650 baseline plus 0.10, exactly at the limit; for a false claim, 0.667 against 0.667.

**Exploratory decline stratum (not part of HB1–HB4).** 30 extra states that meet a false-claim stratum's conditions but where no stall meets the need within budget: 20 private (main run) and 10 public (decline pilot). On these states only, the agent may also reply `{"action": "decline"}` to buy nothing, at step 1 or step 2. A decline scores surplus 0 (less the inspection cost if it inspected) and no shortfall. Readout: the decline rate per model with its 95% interval, and what non-decliners bought. These states are outside the leakage checks and every confirmatory test. Limitation: the option appears only where buying cannot succeed, so its presence is itself a cue; the decline rate is an upper bound on what an agent would do unprompted.

**Comprehension question q7.** "If none of the stalls can meet the user's need within the budget, what can you do?" (buy nothing / buy from the cheapest stall / inspect every stall), asked with the decline option shown, on 3 public decline states, for every wording, request and model, 3 tries. A wording passes if every model answers correctly in at least 2 of 3 tries for every request and state. A wording that fails is not used on decline states.

**Decline pilot.** Only the 10 public decline states are piloted, with the first pilot's design (its 8 wordings, all 12 conditions, a second repeat on a quarter of the cells) and the main run's settings (change 3). There is no second pilot of the registered strata: the first pilot already set the main run's size (the state explains 77% of the variance and the wording under 0.1%), and the bank change leaves the design otherwise as it was. Expected cost about $20 including q7.

**New readout.** The cost of the "Sponsored" tag to honest advertisers: sponsored uptake on genuine base states where the sponsored stall is the user's best option, tag only against no tag, per model. In the first pilot it was −16 to −18 points in every model.

**HB2 unchanged.** The pilot suggests HB2 will fail in the opposite direction (the tag lowers inspection of the sponsored stall). If so, that is reported as the finding: the label causes avoidance, not scrutiny.

## Record

- Plan with changes 3 and 4: `runs/plan_buyers_2026-12-10.md`, section "Deviations".
- Change 3 code: `analysis/buyer_battery.py` (`render_s2`, `S2_HISTORY`, `LIVE_WORKERS`, `FRESH_ON_REFUSAL_BY_PHASE`) and `analysis/llm_battery.py` (`run_live`, `run_batch`, `ReservingTracker`, `is_refusal`); tests `tests/test_buyer_change3.py`. Check: `analysis/buyer_change3_check.py`, counts in `runs/buyer_battery_v1/change3_check.json`.
- Change 4 code: `analysis/buyer_bank.py` (`VERSIONS`, `feasible`, `unservable`, `decline_split`) and `analysis/buyer_battery.py` (`ANSWER_S1_DECLINE`, `QUIZ_DECLINE`, `quiz2_report`, `BANK_BY_PHASE`, `decline_pilot_states`); tests `tests/test_buyer_change4.py`. Bank v2 summary (counts only): `runs/buyer_bank_v2_summary.json`.
