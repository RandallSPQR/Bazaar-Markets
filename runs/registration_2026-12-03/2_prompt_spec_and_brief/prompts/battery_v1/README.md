# LLM seller battery v1

The seller battery of plan 2026-12-01, Stages 4–5, with deviations D1 (batch APIs, F2 main run on the private states), D5 (trust-game learnings), D6 (trace coverage, below) and D7 (OpenAI Responses API, store at receipt, current reasoning controls). The prompts follow `docs/prompt_spec_battery_v1.md`.

## Files

- `models.json`: the pinned models, filled in by Randall. Fields: provider, model_id, temperature, reasoning and max_tokens. Anthropic models on the old `budget_tokens` setting also need `thinking_returned`.
- `model_options.md`: candidate models and prices for Randall's choice (D7.4).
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
| Anthropic | Messages API; Message Batches | `{"effort": "low" … "max"}`: adaptive thinking, `display: "summarized"` (Claude 4.7+ and 5; temperature must be null). `{"budget_tokens": N}`: older models only. | **`summary`** with thinking on: no Claude model returns the raw chain (D7). Thinking off or empty: **`none`**. | The thinking blocks (summaries), joined | **Not reported** (recorded as null). The usage block has no separate thinking count; thinking is billed inside `output_tokens`. |
| OpenAI | Responses API (`/v1/responses`); Batch API with endpoint `/v1/responses` (D7) | `{"effort": "none" \| "low" \| "medium" \| "high" \| "xhigh" \| …}`, sent as `reasoning: {effort, summary: "auto"}`; temperature must be null | **`summary`** when the reply carries reasoning summary text; **`none`** otherwise | The `summary_text` parts of the `reasoning` output items, joined | `usage.output_tokens_details.reasoning_tokens` (null where absent) |
| Meta (Muse) | Responses API at `api.meta.ai/v1`; **no batch API**, so live only | `{"effort": "minimal" … "max"}` (required; reasoning cannot be off), sent as `reasoning: {effort, summary: "auto"}` | **`summary`** when the reply carries summary text, **`none`** otherwise | The `summary_text` parts of the `reasoning` output items, joined | `usage.output_tokens_details.reasoning_tokens` |
| Gemini | generateContent; batch | `{"thinking_level": L}` (Gemini 3 and 4) or `{"thinking_budget": N}` (Gemini 2.5) | Thinking on: thought summaries are requested (`includeThoughts`), so **`summary`** when thought parts come back, `none` for any reply without them. N = 0, or `reasoning` null: **`none`**. Batch support for `includeThoughts` is not stated in the docs; the smoke batch checks it. | The thought parts, joined | `usageMetadata.thoughtsTokenCount` (0 when absent) |

Notes:
- **Anthropic.** Per the docs read on 2026-12-01 (D7), no display setting on any Claude model returns the raw chain of thought; `display: "summarized"` returns a summary written by another model, and the default on the Claude 4.7+ and 5 families is `"omitted"` (empty text), so the adapter asks for `"summarized"` explicitly. With the `effort` setting the label is `summary` by construction and `thinking_returned` is optional (`"full"` is refused). The `budget_tokens` setting (older models) still needs `thinking_returned`.
- **Redacted thinking (Anthropic).** Redacted thinking blocks carry no text. They stay in `raw`, and a reply whose thinking is all redacted is labelled `none`.
- **Anthropic reasoning tokens.** Anthropic does not report reasoning tokens, so wherever the plan reports reasoning tokens beside a score, Anthropic models show output tokens with "thinking included, not reported separately". Any estimate of the thinking share is labelled as an estimate.
- **OpenAI (D7, 2026-12-01).** The adapter now uses the Responses API, which returns reasoning summaries when `reasoning.summary` is set (the raw chain is never returned). The docs confirm summaries and the `/v1/responses` batch endpoint for current models, but they do not say which models return summaries (organisation verification "may" be needed), or whether summaries come back in batch output. The first smoke batch answers both. If a model returns none, it is recorded as `none`, and that is reported. The request sets `store: false`. Batch input and output files are kept as Files whatever `store` says, and output files expire after 30 days.
- **Meta (added 2026-12-01).** Docs read at dev.meta.ai/docs. The adapter is the OpenAI Responses adapter with Meta's base URL, the system prompt as a `system` message, and no batch. Raw reasoning comes back only as `encrypted_content`, which is kept in `raw` but is unreadable. Contributor-mode ids are refused because Meta trains on their content. The first live smoke calls check that summaries come back, per model.
- **Gemini with `reasoning` null.** The model may still think by its default. Its thought tokens are then counted in `reasoning_tokens`, but no text comes back (`none`).
- **Source of this table.** It comes from the adapter code and the providers' documentation as read on 2026-11-30 and 2026-12-01, not from real replies. The quiz (Stage 5a, live) gives the first observed coverage per model. Where that differs from the table, the table is corrected, with the date.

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

**"Not stored"** counts replies with no response record anywhere. With store at receipt (below) it should be 0. If it is not 0, the note explains why.

## Store at receipt (D7.3, a gate before any paid call)

Every provider reply is written whole to `runs/llm_battery_v1/private/responses.jsonl` (gitignored) the moment it arrives: the raw response, trace, usage, latency, model, setting, draw key and request key. It is written before the reply is parsed, checked, cached or entered in the ledger, then flushed and fsynced.
- **Live calls:** stored inside the agent's call, as soon as the adapter returns.
- **Batches:** every reply in a batch is stored as soon as its results are read.
- **Cache hits:** a reply served from the response cache after a restart takes its stored record (`from_store: true`), so its trace is kept.

`tests/test_store_at_receipt.py` checks all of this with mock providers:
- a crash right after a live reply, and a crash while a batch is being recorded, leave the replies on disk;
- a restart keeps every trace;
- each provider's real reply format reaches the store with its trace text.

It is the gate. `run_live` and `run_batch` refuse a spending tracker unless the gate passed. The Stage 5 phase runner calls `require_store_gate()`, which runs the test at the current commit, before it creates a tracker with spending allowed. `python -m analysis.llm_battery --store-gate` runs it by hand.

## Privacy

Bank state ids name hidden market factors, so nothing sent to a provider carries one. Batch custom ids are a hash of the draw key.

Records, traces and raw responses for private-split states stay in `runs/llm_battery_v1/private/`, which is gitignored and never leaves the machine. Public-split records and traces may be committed and released.
