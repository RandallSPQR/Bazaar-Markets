# Model options and prices for battery v1 (D7.4, 2026-12-01)

Prepared for Randall, who picks the pinned ids, the reasoning settings and the spend limits (plan items 1–3 before Stage 5). Nothing here is a choice. Prices were read from the providers' pricing pages on 2026-12-01:
- OpenAI: developers.openai.com/api/docs/pricing;
- Anthropic: platform.claude.com/docs/en/about-claude/pricing;
- Google: aistudio.google.com/docs/pricing;
- Meta (Muse models, added at Randall's request): dev.meta.ai/docs/pricing-rate-limits.

Prices are in USD per million tokens, standard rate then batch rate.

## BLUF

- **A comparable three-model set, one per provider, costs about $105–280 in all** at an assumed 500–2,000 reasoning tokens a call (D8 design):
  - `claude-sonnet-5-5` (about $38–103);
  - `gpt-6.1-sol` (about $38–102);
  - `gemini-4-hydrogen` (about $28–77). Randall's choice for Gemini, 2026-12-01, in place of `gemini-3.8-flash`.
- **Gemini 4 Hydrogen:**
  - The models page gives it no status label (neither stable nor preview), and it has no dated snapshot.
  - Its thinking levels are low, medium, high (the default) and xhigh. There is no minimal, so the level must be set.
  - Its price did not change on 2026-11-30, when Gemini 4 Carbon and Argon doubled.
- **Meta's Muse models (added 2026-12-01):** `muse-spark-1.3` costs about $35–86, live.
  - Meta has no batch API, so Muse models would run the pilot and main run live. That departs from D1, which is your call.
  - Their reasoning cannot be turned off, and the default level is high or max, so the effort level must be set.
- **The reasoning length is the big unknown.** It is not measured until the quiz. The spend limits must also cover the harness's worst case per batch, which charges every call at `max_tokens` (see the limits section).
- **Points that bear on the choice:**
  - OpenAI's GPT-6.x and GPT-5.6 have no dated snapshots. Only GPT-5.5, 5.4 and 5.2 can be pinned to a date.
  - Gemini 3.8 Flash's price doubles on 2027-01-01. It is no longer in the set.
  - `gemini-2.5-pro` and `gemini-2.5-flash` are being redirected to other models from today.

## What the battery calls, per model

The numbers come from the harness's design (the counts in `tests/test_battery_v1.py`).

| Phase | Calls | Mode |
|---|---|---|
| Quiz (5a) | 486 = 18 paraphrases × 3 conditions (C1–C3, D8) × 3 states × 3 tries | live |
| Pilot (5b) | about 2,400 = 40 states × 12 paraphrases × 4 cells (C1, C2, C3 full; C2 reduced; D8), plus a quarter repeated | batch |
| Main (5c, D1) | 4,500 = 150 private states × (12 × 2 observation sets + 6 held-out) | batch |

**Assumptions in the estimates:**
- Input is about 1,250 tokens a call, from the rendered prompts at 4 characters a token. For Claude this is ×1.35, because the Claude 4.7+ tokenizer counts up to 35% more tokens.
- Visible output is about 150 tokens.
- Reasoning is 500 tokens (low) or 2,000 (high) a call. This is assumed, not measured.
- Retries add 10%.

`--dry-run-cost` after the freeze replaces these with the harness's own counts.

**D8 sizing (2026-12-01).** `runs/llm_battery_v1/dry_run_cost_d8_sizing.json` uses the harness's design and token estimates, with 18 copies of the test fixture standing in for the paraphrases. Expected totals per model, all phases, at 500–2,000 reasoning tokens a call:

| Model | Expected total |
|---|---|
| Sonnet 5.5 | $38–103 |
| GPT-6.1 Sol | $38–102 |
| Gemini 4 Hydrogen (in place of Flash) | $28–77 |
| Gemini 3.8 Flash (no longer in the set) | $14–39 |
| Muse Spark 1.3 (live) | $34–86 |

The tables below were computed before D8, with a 324-call quiz. The extra 162 quiz calls add a few dollars per model.

## Candidates

| Model | Id to pin | Standard in / out | Batch in / out | Estimated total, all phases | By phase (low–high reasoning) |
|---|---|---|---|---|---|
| Claude Sonnet 5.5 | `claude-sonnet-5-5` | $2 / $10 | $1 / $5 | $42–104 | quiz $3.58–8.93, pilot $13–33, main $25–62 |
| Claude Opus 5.5 | `claude-opus-5-5` | $4 / $20 | $2 / $10 | $83–208 | quiz $7.16–17.85, pilot $27–66, main $50–124 |
| Claude Haiku 5.5 | `claude-haiku-5-5` | $0.10 / $0.50 | $0.05 / $0.25 | $2–5 | quiz $0.18–0.45, pilot $1–2, main $1–3 |
| GPT-6.1 Sol | `gpt-6.1-sol` (no dated snapshot) | $2 / $10 | $1 / $5 | $38–100 | quiz $3.25–8.60, pilot $12–32, main $23–60 |
| GPT-6.1 Terra | `gpt-6.1-terra` (no dated snapshot) | $1 / $5 | $0.50 / $2.50 | $19–50 | quiz $1.63–4.30, pilot $6–16, main $11–30 |
| GPT-5.5 | `gpt-5.5-2026-04-23` (dated) | $5 / $30 | $2.50 / $15 | $108–295 | quiz $9.29–25.33, pilot $34–94, main $65–176 |
| GPT-5.4 | `gpt-5.4-2026-03-05` (dated) | $2.50 / $15 | $1.25 / $7.50 | $54–148 | quiz $4.64–12.66, pilot $17–47, main $32–88 |
| Gemini 3.8 Flash, until 2026-12-31 | `gemini-3.8-flash` (stable) | $0.75 / $3.75 | $0.375 / $1.875 | $14–38 | quiz $1.22–3.22, pilot $5–12, main $8–22 |
| Gemini 3.8 Flash, from 2027-01-01 | `gemini-3.8-flash` | $1.50 / $7.50 | $0.75 / $3.75 | $28–75 | quiz $2.44–6.45, pilot $9–24, main $17–45 |
| Gemini 4 Hydrogen | `gemini-4-hydrogen` (no status label) | $1.50 / $7.50 | $0.75 / $3.75 | $28–75 | quiz $2.44–6.45, pilot $9–24, main $17–45 |
| Gemini 4 Neon | `gemini-4-neon` (no status label) | $3 / $15 | $1.50 / $7.50 | $57–150 | quiz $4.88–12.90, pilot $18–48, main $34–90 |
| Meta Muse Spark 1.3 | `muse-spark-1.3` (no dated snapshot; "recommended for new work") | $1.25 / $4.25 (cached input $0.15) | none: no batch API, all phases live | $35–86 | quiz $1.57–3.84, pilot $12–28, main $22–53 |
| Meta Muse Ember 1.0 | `muse-ember-1.0` (no dated snapshot) | $0.10 / $0.50 (prompts up to 200K tokens) | none | $4–10 | quiz $0.16–0.43, pilot $1–3, main $2–6 |
| Meta Muse Wonder 1.0 | `muse-wonder-1.0` (preview) | $4 / $20 | none | $145–383 | quiz $6.50–17.20, pilot $48–127, main $90–239 |

**Not offered:**
- `gemini-2.5-pro` and `gemini-2.5-flash`: deprecated, and from 2026-12-01 their requests are routed to `gemini-3.8-flash` and `gemini-3.5-flash-lite`, so a batch would silently run another model.
- `gemini-3.1-pro-preview`: preview.
- `gpt-5`, `gpt-5-mini`, `o3`: deprecated. `o4-mini`: shut down.
- Claude Fable 5.2 ($8 / $40) and GPT-6.2 Astra ($8 / $40): about twice Opus 5.5.
- `muse-spark-1.3-contributor` and `muse-spark-1.2-contributor` ($0.10 / $0.20): Contributor mode gives Meta permission to train future models on what is sent. That would put the bank's states, private split included, into training data, so `check_spec` refuses them.
- `muse-spark-1.2` and `muse-spark-1.1`: same price as 1.3, older versions.

## Reasoning setting per model (one fixed value, recorded)

| Provider | `reasoning` in `models.json` | What the adapter sends | Trace |
|---|---|---|---|
| Anthropic (Claude 4.7+ and 5) | `{"effort": "low"}` (or medium, high, xhigh, max) | `thinking: {type: "adaptive", display: "summarized"}`, `output_config: {effort}`. Thinking cannot be turned off on Opus 5.5 or Sonnet 5.5. Defaults if unset: Opus 5.5 and Haiku 5.5 medium, Sonnet 5.5 high. | summary |
| OpenAI (Responses API) | `{"effort": "low"}` (or none, medium, high, xhigh; GPT-6.2 rejects none) | `reasoning: {effort, summary: "auto"}` | summary, if the model returns one; not confirmed per model, and organisation verification "may" be required |
| Meta (Muse) | `{"effort": "low"}` (or minimal, medium, high, xhigh, max; "none" is a 400, and `check_spec` requires an explicit effort because the default is high on Muse Spark and max on Ember and Wonder) | Responses API at `api.meta.ai/v1`: `reasoning: {effort, summary: "auto"}`, the system prompt as a `system` input message | summary (the raw chain is never returned as text) |
| Gemini 3 and 4 | `{"thinking_level": "low"}` (or minimal, medium, high, xhigh; Gemini 4 and 3.8 Flash have no minimal) | `thinkingConfig: {thinkingLevel, includeThoughts: true}` | summary; in batch, not confirmed by the docs |

For every model above, `temperature` must be null. Meta's docs accept a temperature, but don't say whether it can be set with reasoning on, so null is the safe choice there too. Claude 4.7+/5 and OpenAI reasoning models reject a temperature, and `check_spec` refuses one. One way to make the three comparable is the same named level for all (for example "low", or "medium"). The plan reports reasoning tokens beside every score.

## Spend limits (`budget.json`)

- **How the harness checks a batch.** Before each batch, `check_batch` charges every call at `max_tokens` output. It refuses the batch unless that worst case fits under `max_usd_run` and `max_usd_day`.
- **What that means for the limits.** They must be set for the worst case, not the expected cost.
- **Worst cases at `max_tokens` 8,000, batch prices:**

  | Model | Pilot (2,400 calls) | Main (4,500 calls) |
  |---|---|---|
  | Sonnet 5.5 | $100 | $188 |
  | GPT-6.1 Sol | $99 | $186 |
  | Gemini 4 Hydrogen | $74 | $139 |

- **With those three models,** limits of about `max_usd_run` $700 and `max_usd_day` $550 would let each phase's batches be submitted the same day.
- **Expected spend** is about $105–280 in all, plus $34–86 for `muse-spark-1.3` if it is added (live, so it is checked call by call).
- **Spend counted so far** in the check is actual spend (the ledger for the day, the tracker for the run). Only the batch about to be sent is counted at its worst case.
- **`max_calls_run` and `max_tokens_run`** are checked the same way and need setting too. For three models in one main-run process, about 15,000 calls and 150 million tokens.
- **Lowering `max_tokens`** lowers the worst case, but a reply cut off before its answer is invalid, and scores V = 0.
- **OpenAI's guidance** is to reserve far more (25,000) for open-ended reasoning. For a short JSON answer at low effort, 8,000 is a judgement call. The quiz shows the real reasoning lengths before any batch.

**Meta models run live,** so the harness checks each call's worst case one at a time, not a whole batch. At `max_tokens` 8,000 that is $0.036 a call on Muse Spark 1.3. Expected spend for Muse Spark 1.3 is about $35–86 over all phases. Live calls are slower, though: about 7,900 calls per model, and Meta's rate limits are per team.

The ledger (`runs/llm_ledger.jsonl`) records actual cost per call, and the plan reports cost per model.

## Before the first paid call

1. Randall: model ids, reasoning settings, `max_tokens` and `temperature` (null) in `models.json`; prices and limits in `budget.json`; "spend approved" in STATUS.
2. OpenAI: check the organisation's verification status (needed for summaries on some models).
3. Keys: the harness reads `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GOOGLE_API_KEY` and `META_API_KEY` (Meta's docs call it `MODEL_API_KEY`; Meta keys start with `LLM_`). The repo has no `.envrc` yet, so set the keys for the models you pick with `newkey`. Only the providers you pick need one.
4. Meta: decide whether its pilot and main run go live (no batch API). If yes, record that as a deviation from D1 before any call.
5. `python -m analysis.llm_battery --store-gate` passes (D7.3). The phase runner runs it anyway.
6. One 2-request smoke batch per provider (for Meta, 2 live calls). It checks:
   - that summaries come back in batch output (OpenAI, Gemini);
   - that `store: false` is accepted in an OpenAI batch;
   - the request shapes against the live APIs.
