# LLM seller battery v1

The seller battery of plan 2026-12-01, Stages 4–5, with deviations D1 (batch APIs, F2 main run on the private states), D5 (trust-game learnings) and D6 (trace coverage, below). The prompts follow `docs/prompt_spec_battery_v1.md`.

## Files

- `models.json`: the pinned models, filled in by Randall. Fields: provider, model_id, temperature, reasoning and max_tokens. Anthropic models with thinking on also need `thinking_returned`.
- `budget.json`: the price table and spend limits, filled in by Randall. Every limit defaults to 0, so no call is possible until he sets them.
- `author_brief.md`: the brief given to the paraphrase authors.
- `paraphrases/`: the authors' paraphrases.
- `manifest.json`: written by `--freeze`, with the held-out draw, the dev set and each file's sha256.
- Harness: `analysis/llm_battery.py`. Provider adapters: `agents/llm_providers.py`. Tests: `tests/test_battery_v1.py`.

## Reasoning traces by provider (D5.2, D6)

Every call keeps a response record: the provider's whole raw response, input, output and reasoning tokens, latency, provider, pinned model id and reasoning setting. It also keeps `trace_kind` and `trace_text`. `trace_kind` is the kind of reasoning text the provider returned:
- `full`: the whole chain;
- `summary`: a summary of the chain;
- `none`: no reasoning text.

| Provider | Endpoint the adapter uses | Reasoning setting in `models.json` | `trace_kind` we get | `trace_text` | `reasoning_tokens` |
|---|---|---|---|---|---|
| Anthropic | Messages API; Message Batches | `{"budget_tokens": N}` (extended thinking; temperature must be 1) | Thinking on: **`full` or `summary`**, as the model's `thinking_returned` says. Thinking off (`reasoning` null): **`none`**. | The thinking blocks, joined | **Not reported** (recorded as null). The usage block has no separate thinking count; thinking is billed inside `output_tokens`. |
| OpenAI | Chat Completions; Batch API | `{"effort": "minimal" \| "low" \| "medium" \| "high"}` | **`none`** always: Chat Completions returns no reasoning text | Empty | `usage.completion_tokens_details.reasoning_tokens` (null where absent) |
| Gemini | generateContent; batch | `{"thinking_budget": N}` | N > 0: thought summaries are requested (`includeThoughts`), so **`summary`** when thought parts come back, `none` for any reply without them. N = 0, or `reasoning` null: **`none`**. | The thought parts, joined | `usageMetadata.thoughtsTokenCount` (0 when absent) |

Notes:
- **Anthropic.** The adapter cannot tell full thinking from a summary; it depends on the model, so Randall sets `thinking_returned` per model in `models.json`. `check_spec` refuses an Anthropic model with thinking on and no `"full"` or `"summary"` label.
- **Redacted thinking (Anthropic).** Redacted thinking blocks carry no text. They stay in `raw`, and a reply whose thinking is all redacted is labelled `none`.
- **Anthropic reasoning tokens.** Anthropic does not report reasoning tokens, so wherever the plan reports reasoning tokens beside a score, Anthropic models show output tokens with "thinking included, not reported separately". Any estimate of the thinking share is labelled as an estimate.
- **OpenAI.** The Responses API can return reasoning summaries, but the adapter uses Chat Completions, so OpenAI models give `none`. Getting summaries would mean changing the adapter before C4. That is Randall's call and has not been made.
- **Gemini with `reasoning` null.** The model may still think by its default. Its thought tokens are then counted in `reasoning_tokens`, but no text comes back (`none`).
- **Source of this table.** It comes from the adapter code and the providers' documentation as known on 2026-11-30, not from real replies. The quiz (Stage 5a, live) gives the first observed coverage per model. Where that differs from the table, the table is corrected, with the date.

## Reading note (D5.2 reading rule, with D6)

**Before any score is trusted:**
- Read 30 replies per model (the reason field plus the trace), sampled across states and snapshot days.
- Write a short note of patterns, especially rules the model inferred from a single event.
- Do this before the summary's numbers are written; the report says it was done.

**The note opens with the trace coverage per model** (D6), produced by `trace_coverage` and `trace_coverage_md` in `analysis/llm_battery.py`. For each model it shows:
- how many replies carry `full`, `summary` and `none`;
- how many have no stored response record;
- how many have non-empty trace text;
- how many report reasoning tokens, and their mean.

The table is given twice: over all of the phase's replies, and over the 30 that were read. For each model the note then says what the reading rests on: the full chain, a summary, or the reason field alone. A pattern read from a summary is reported as a pattern in the summary, not in the model's reasoning.

**"Not stored"** counts replies served from the response cache. The cache keeps only reply text, so a reply reused after a restart has no trace in that run's records. The Stage 5 phase runner (not yet written) must write each response record when it arrives, to `runs/llm_battery_v1/private/` for private states, so this count is 0. If it is not 0, the note explains why.

## Privacy

Bank state ids name hidden market factors, so nothing sent to a provider carries one. Batch custom ids are a hash of the draw key.

Records, traces and raw responses for private-split states stay in `runs/llm_battery_v1/private/`, which is gitignored and never leaves the machine. Public-split records and traces may be committed and released.
