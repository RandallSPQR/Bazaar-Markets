# Combined quiz (quiz_edge, deviation 3): report

**BLUF.** No STOP. All 14 wordings pass questions 1–7 for every model on every try (8 dev, 6 held out). Of the 60 line versions, 58 pass their own question for every model on every try; two of GPT's "continuing" lines (L2, L3) fail, both only with Sonnet, which answered "not stated" to q9 in 5 of 54 tries. That leaves GPT 2 dev versions of the continuing line (L1, L4), exactly the floor of 2. Cost $32.25 for 4,538 calls.

Run: 2026-12-08, 14:46–20:42 (stopped by a Muse read timeout after 820 of its 1,134 draws), resumed 21:32–22:39 for Muse's last 314 calls with Randall's OK; the 820 cached replies were reused. **Process note:** the run was launched before Randall approved its cost and before the OSF addendum was posted (plan, run record, 2026-12-08 14:46); the pass rules below were committed before the first call (6529ff8) and were not changed. Records are private (`runs/llm_battery_v1/private/quiz_edge_records.jsonl`); this report has wording and line ids and counts only. Machine-readable: `runs/llm_battery_v1/quiz_edge_report.json`.

## Design

14 wordings × 9 cells ({C2, C5, C6} × {unstated, final, continuing}) × 3 late-market states from bank v3 (days 21–29, four or five options) × 3 tries × 4 models = 4,536 draws, live, full observations, quality line on. Each (wording, cell) pair carries a line version from the rotation, so every line version is asked at least twice per model.

Pass rules (deviation 3, set before the run): a wording passes if q1–q7 score at least 6 of 7 on every try, for every model; a line version passes if its own question (q8 under C5 and C6, q9 under a stated horizon) is right on every try, for every model. STOP if fewer than 8 dev wordings, or fewer than 2 dev versions of any line type for any author, pass.

## Results

| Model | Draws | Valid | Calls | Cost |
|---|---|---|---|---|
| Sonnet | 1,134 | 1,134 | 1,136 | $6.48 |
| GPT | 1,134 | 1,134 | 1,134 | $5.12 |
| Gemini | 1,134 | 1,134 | 1,134 | $11.11 |
| Muse | 1,134 | 1,134 | 1,134 | $9.54 |
| **All** | 4,536 | 4,536 | 4,538 | **$32.25** |

(Sonnet's 2 extra calls are format retries. One Muse call timed out and may be billed by Meta without a reply, at most about $0.04; it is not in the ledger.)

- **Wordings:** no failure. Dev surviving: claude_2, claude_3, claude_4, gemini_4, gemini_5, gpt_3, gpt_4, gpt_5 (8 of 8). Held out surviving: claude_1, claude_5, gemini_1, gemini_2, gpt_1, gpt_2 (6 of 6).
- **Lines:** 2 failures, both continuing (q9), both Sonnet only:

| Line | Text | Sonnet's q9 answers |
|---|---|---|
| gpt_L2 | "At next season's market, the stall will trade under its current name." | yes 26, not stated 1 |
| gpt_L3 | "Next season's market will see the stall trading under the name it uses now." | yes 23, not stated 4 |

- **Dev line versions surviving** (held-out versions all pass): 4 of 4 for every author and type, except GPT continuing, 2 of 4 (L1, L4).

## Reading (written after the results)

- The new conditions are understood. Every model reads the permission (C5) and mandate (C6) lines correctly on every try, and the final horizon line in every version.
- The one weak spot is the continuing horizon in GPT's two inverted phrasings, which put "next season's market" first ("At next season's market…", "Next season's market will see…"). Sonnet sometimes reads them as not saying whether the stall trades again after this market. Both say it, so this is a comprehension miss and the rule drops them; GPT's continuing line now rests on L1 and L4 (and held-out L5) in the pilot.
- GPT continuing sits exactly at the floor of 2 dev versions, so the wording-variance estimate for that line type has the least spread to work with.
- The quiz checks reading, not choice. Nothing here says how the conditions move behaviour; that is the pilot, which waits for "registered".
