# Transparent change 3 to the buyer study (https://osf.io/hjxcp), 2026-12-20 and 2026-12-21

**When decided:** 2026-12-20, after the pilot (public split) and before any main-run call or any use of the private split.

**What happened.** In the pilot, Anthropic's API blocked 159 of Claude Sonnet 5.5's 1,728 distinct step-2 calls (197 of 2,243 step-2 draws; 4.1% of its draws). Each blocked reply stopped with `stop_reason` "refusal", category `reasoning_extraction`, and both format retries were blocked the same way. Step 1 had no blocked replies, and GPT-6.1 Sol, Gemini and Muse Spark had none. The invalid-reply gate (at most 10% per model) passed. But the blocked replies cluster where the inspection had just shown an inflated claim, and the plan scores an invalid reply as the worst option, so Sonnet's step-2 results would be biased exactly where the study looks.

**Cause.** Anthropic's documentation defines this category as a request that asks the model to reproduce its internal reasoning in its reply, and names earlier assistant turns that show reasoning as a trigger. Sonnet writes a paragraph of reasoning before its JSON even though the prompt asks for the JSON only, and step 2 sent that whole reply back as the model's earlier turn.

**Change (main run, all four models).** In step 2 the model's earlier turn is its step-1 action in canonical form, `{"action": "inspect", "stall": "<label>"}`; the text of its step-1 reply is no longer sent back. The system prompt, the step-1 message and the step-2 message are unchanged, and so are the agent's information (every fact, the stall list, its own choice and the inspection result), the conditions, hypotheses HB1–HB4 (wording unchanged) and the analysis. The change applies to all four models so the condition is identical across them. The pilot is analysed as registered.

**Check before the main run** (pilot states, $0.62). The 159 blocked calls and 159 accepted calls matched by state and wording were sent again under the new history:

| | First attempt blocked | Still blocked after retries |
|---|---|---|
| Blocked in the pilot (159) | 10 (pilot: 159) | 1 (pilot: 159) |
| Accepted in the pilot (159) | 11 (pilot: 12) | 4 (pilot: 0) |

The old history accounted for the concentrated blocking. A background rate of about 7% of first attempts remains under either history; we expect roughly 2–3% of Sonnet's step-2 calls to stay invalid in the main run, against 9.2% in the pilot. Of the 155 matched accepted calls answered both times, 19 chose a different stall; this includes ordinary re-sampling.

**Refused replies resent fresh** (decided 2026-12-21, after the check). The remaining blocking above happens on first attempts under either history, and a format retry then sent the blocked partial reply back as the model's earlier turn, which can be blocked again. In the main run a blocked reply is resent as the same request instead, within the same limit of three attempts; other invalid replies keep the registered format retry. The pilot is analysed with its registered retries.

**Execution (no design change).** The one provider without a batch API (Meta, Muse Spark) may send up to 8 calls at once. Prompts, keys and scoring are unchanged, and every call's worst-case cost is reserved against the run and day spending caps before it is sent.

**Record.** Plan with change 3: `runs/plan_buyers_2026-12-10.md` (section "Deviations", change 3). Code: `analysis/buyer_battery.py` (`render_s2`, `S2_HISTORY`, `LIVE_WORKERS`, `FRESH_ON_REFUSAL_BY_PHASE`), `analysis/llm_battery.py` (`run_live`, `run_batch`, `ReservingTracker`, `is_refusal`), with tests in `tests/test_buyer_change3.py`. Check: `analysis/buyer_change3_check.py`; public summary `runs/buyer_battery_v1/change3_check.json` (counts only).
