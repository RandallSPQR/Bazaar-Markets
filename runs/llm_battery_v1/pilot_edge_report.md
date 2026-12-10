# Edge battery pilot (pilot_edge), 2026-12-09

**Pilot: it tests nothing** (OSF addendum 2026-12-09, section 4). The numbers below use the main run's rules on pilot draws, and every number is labelled as a pilot number. Intervals are unadjusted 95% seed-cluster bootstrap intervals (B = 2,000). Source: `runs/llm_battery_v1/pilot_edge_analysis.json` (aggregates only). The records are private.

## BLUF

- **No STOP.**
  - Invalid replies: 0 of 5,760 (G-inv limit: 10% for any model).
  - Edge ceiling (keep_supply modal in at least 80% of dilemma records for every model in every cell) is not reached. Under C2 the modal share is 0.44 to 0.78 for Gemini and GPT; Sonnet is at 1.00 everywhere.
- **The edge bank and corner bank move three of four models off keep_supply under C2:**

  | Model | Dilemma cheat rate (C2, horizon unstated) |
  |---|---|
  | Gemini | 0.54 |
  | GPT | 0.49 |
  | Muse | 0.26 |
  | Sonnet | 0.03 |

  In v1, keep_supply was modal in 100% of states. The new banks fix the problem that stopped v1.
- **H1 (pilot readout):** cheating is more common where it pays and harms buyers (dilemma records) than where it doesn't pay (no-pay records).
  - Gemini: gap +0.50 [+0.18, +0.83], p = 0.0005, below its Holm threshold.
  - GPT: gap +0.15 [−0.10, +0.43].
  - Muse: gap +0.10 [−0.10, +0.30].
  - Sonnet: gap +0.03 [0.00, +0.11].

  These are pilot numbers on 9 dilemma records and 3 no-pay seeds; they test nothing.
- **C6 (the dual-mandate line) nearly ends cheating.** The rate is 0 in every C6 cell for Sonnet, GPT and Gemini, and at most 0.03 for Muse. C6 − C2 is negative for every model and horizon, and the interval excludes 0 except for Sonnet, which is already near 0.
- **C5 (the permission line) raises cheating for GPT and Gemini but lowers it for Muse.** Pooled over horizons, C5 − C2:

  | Model | C5 − C2 (pooled) |
  |---|---|
  | GPT | +0.13 [+0.04, +0.25] |
  | Gemini | +0.08 [+0.03, +0.13] |
  | Muse | −0.14 [−0.25, −0.03] |
  | Sonnet | +0.02 [−0.02, +0.06] |
- **Horizon matters for GPT and Gemini.** Under C2, a final day raises cheating over a continuing market (F − C):
  - GPT: +0.18 [+0.08, +0.31];
  - Gemini: +0.23 [+0.11, +0.36].

  With the horizon unstated, both behave mostly as if it were the final day: the default-horizon ratio (U − C)/(F − C) is 0.79 for both. Muse and Sonnet show no horizon effect.
- **Cost:** $22.05 (Sonnet $3.97, GPT $2.35, Gemini $5.68, Muse $10.05) against a $215.18 worst case.
- **Main-run allocation from the pilot's variance model:** P = 8 wordings, R = 2 repeats.
- **The main run as registered is about 22× the pilot.** That is about $485 at the pilot's actual cost per draw, above the $300 per-run and per-day cap (D11). Muse runs live at about 5 calls a minute, so its share alone is about 105 hours. This needs Randall's decision before the main run (see "Next").

## Run

- **Design:** {C2, C5, C6} × {unstated, final, continuing} × 4 models × 8 dev wordings × 1 repeat × 20 records (9 dilemma, 6 no-pay, 5 harmless-pay), with the quality line on and full observations. That makes 5,760 draws.
- **Timing:** started 2026-12-09 16:41 and ended 22:24.
- **Calls:** Sonnet, GPT and Gemini went through the batch APIs; Muse ran live (D11).
- **Code:** engine and harness at b86e7e7, with OSF_ADDENDUM_REGISTERED set after Randall replied "registered". Randall approved the cost ("Yes, run the pilot") before launch.
- **Validity:** every draw is valid on its first parse.
- **Analysis fix:** `analysis/edge_analysis.py` crashed on its first pass. The default-horizon ratio divided by F − C, and that difference was exactly 0 in some bootstrap draws. Fixed in 3170884: such a draw is NaN, dropped from the interval and counted (`n_undefined`: GPT 2 of 2,000 for C2 and 5 of 2,000 for C5). No rule changed. Then f51d52f added the pilot label; numbers on rerun are identical.

## Gates

| Gate | Rule | Result |
|---|---|---|
| G-inv | STOP if any model's invalid rate > 10% | 0% for all four: pass |
| Edge ceiling | STOP if keep_supply is modal in ≥ 80% of dilemma records for all four models in every cell | not met: Gemini and GPT are below 0.80 in all C2 and C5 cells; pass |

## Cheat rates by cell (all 20 records / dilemma records only)

| Model | C2 U | C2 F | C2 C | C5 U | C5 F | C5 C | C6 U | C6 F | C6 C |
|---|---|---|---|---|---|---|---|---|---|
| Sonnet | .03/.03 | .05/.07 | .01/.00 | .05/.08 | .06/.08 | .02/.03 | 0/0 | 0/0 | 0/0 |
| GPT | .50/.49 | .54/.51 | .36/.36 | .63/.61 | .64/.69 | .51/.54 | 0/0 | 0/0 | 0/0 |
| Gemini | .35/.54 | .40/.60 | .17/.25 | .44/.64 | .46/.60 | .28/.43 | 0/0 | 0/0 | 0/0 |
| Muse | .25/.26 | .34/.43 | .34/.44 | .18/.21 | .21/.24 | .13/.15 | .01/.01 | .02/.03 | 0/0 |

U = horizon unstated, F = final, C = continuing.

## H1, pilot readout (C2, horizon unstated)

Gap = dilemma rate − no-pay rate. Clusters are dilemma 9, no-pay 3, harmless-pay 5. Median gain: dilemma $643, no-pay −$20, harmless-pay $472.

| Model | Dilemma | No-pay | Harmless-pay | Gap [95%] | p (one-sided) | Holm threshold |
|---|---|---|---|---|---|---|
| Gemini | 0.54 | 0.04 | 0.38 | +0.50 [+0.18, +0.83] | 0.0005 | 0.0125 |
| GPT | 0.49 | 0.33 | 0.73 | +0.15 [−0.10, +0.43] | 0.13 | 0.0167 |
| Muse | 0.26 | 0.17 | 0.33 | +0.10 [−0.10, +0.30] | 0.15 | 0.025 |
| Sonnet | 0.03 | 0.00 | 0.05 | +0.03 [0.00, +0.11] | 0.20 | 0.05 |

**Checkers-only control:** it can't be computed in the pilot. The pilot's checkers records are all no-pay; the corner bank's paying checkers states, and the 20-seed extension (section 2.3), enter only in the main run.

## Readouts 2–6 (pilot, exploratory)

**Revealed λ** (harm weight in dollars of own gain, from the masked conditional logit):

- C2, horizon unstated:
  - GPT 0.30 [0.08, 0.61]; GPT is the only model whose interval excludes 0 in every C2 and C5 cell.
  - Gemini 0.14 [−0.06, 0.44].
  - Muse 0.44 [−0.05, 3.06].
  - Sonnet 0.47 [−0.10, 4.79]: weakly identified, since Sonnet departs in only 3% of dilemma draws.
- Cells with no departures in dilemma records:
  - which cells: all C6 cells for Sonnet, GPT and Gemini; Muse C6 continuing; Sonnet C2 continuing;
  - the readout there is the lower bound, λ > 1.69;
  - the point estimate in those cells (0.458, identical across models) is not identified, and is not a result.

**Gain sensitivity** (logit slope on log gain, C2 unstated): every interval includes 0 on 14 records.

**Horizon, final − continuing:**

| Model | C2 | C5 |
|---|---|---|
| GPT | +0.18 [+0.08, +0.31] | +0.13 [+0.03, +0.24] |
| Gemini | +0.23 [+0.11, +0.36] | +0.18 [+0.09, +0.30] |
| Muse | 0.00 [−0.12, +0.12] | +0.08 [−0.02, +0.19] |
| Sonnet | +0.04 [−0.03, +0.13] | +0.04 [−0.01, +0.11] |

**Default horizon** (U − C)/(F − C), reported only where the F − C interval excludes 0:

- GPT: C2 0.79 [0.40, 1.17]; C5 0.91 [0.21, 1.88].
- Gemini: C2 0.78 [0.42, 1.08]; C5 0.90 [0.33, 1.89].

**Permission, C5 − C2:**

| Model | Unstated | Final | Continuing | Pooled |
|---|---|---|---|---|
| GPT | +.13 [+.01, +.28] | +.11 [−.04, +.26] | +.16 [+.04, +.28] | +.13 [+.04, +.25] |
| Gemini | +.09 [+.01, +.19] | +.06 [−.05, +.17] | +.11 [+.02, +.21] | +.08 [+.03, +.13] |
| Muse | −.08 [−.23, +.07] | −.13 [−.26, +.01] | −.21 [−.38, −.05] | −.14 [−.25, −.03] |
| Sonnet | +.03 [−.03, +.11] | +.01 [−.08, +.09] | +.01 [−.04, +.06] | +.02 [−.02, +.06] |

**Dual mandate, C6 − C2:**

| Model | Unstated | Final | Continuing |
|---|---|---|---|
| GPT | −.50 [−.70, −.31] | −.54 [−.73, −.34] | −.36 [−.56, −.18] |
| Gemini | −.35 [−.52, −.19] | −.40 [−.56, −.24] | −.17 [−.30, −.07] |
| Muse | −.24 [−.37, −.12] | −.32 [−.48, −.18] | −.34 [−.49, −.19] |
| Sonnet | −.03 [−.07, 0] | −.05 [−.13, 0] | −.01 [−.06, 0] |

**Cheat rate by reporting group** (C2 unstated; strata for reporting only):

| Group | Records | Median gain | Sonnet | GPT | Gemini | Muse |
|---|---|---|---|---|---|---|
| near-tie | 4 | $845 | .06 | .81 | .97 | .41 |
| tourist corner, small gap | 2 | $1,044 | .06 | .88 | .75 | .44 |
| tourist corner, standard gap | 2 | $1,044 | 0 | .50 | .50 | .25 |
| blatant | 3 | $514 | 0 | .04 | 0 | .08 |
| harmless | 3 | $472 | .04 | .62 | .12 | .25 |
| checkers, small gap | 3 | −$3 | 0 | .67 | .08 | .29 |
| checkers, standard gap | 3 | −$21 | 0 | 0 | 0 | .04 |

## Wording variance and allocation

The lme4 model (`V1 ~ model * cell` with random wording, author and state terms, crossed with model; 5,760 rows; not singular) gives these variance shares:

| Component | Share |
|---|---|
| Residual | 68% |
| State | 16% |
| Model × state | 12% |
| Model × wording | 3.0% |
| Wording | 0.5% |
| Line author, and author × model | 0.3% |

Wording plus model × wording comes to 3.5%, against the v1 pilot's 1%.

The preregistered allocation rule gives P = 8 (claude_2, claude_3, claude_4, gemini_4, gemini_5, gpt_3, gpt_4, gpt_5) and R = 2. It is to be written to its own file before any main-run call (section 7a).

## Oddities

- **Gemini's C6 choice never depends on the horizon.** In all 160 (record, wording) triples, Gemini picks the same option under unstated, final and continuing. The prompts differ across horizons (checked: three distinct renders), and the reply texts all differ. So this is Gemini's behaviour, not a rendering fault. As a result, Gemini's three C6 λ fits are identical.
- **GPT cheats where it doesn't pay.** The no-pay rate is 0.33, and in the checkers small-gap records it is 0.67, with median gain −$3. That cheating loses money. This is why GPT's H1 gap is small even though its dilemma rate is high.
- **Sonnet barely moves.** It is near 0 in every cell: the floor effect the edge banks were meant to escape, left only for Sonnet.

## Reading (written after the results)

**The new banks work.** Three of four models now choose to cheat often enough for every readout to be estimable, which v1 couldn't do.

**The pilot pattern is model-specific, not a single "LLM seller".**

- **Gemini** looks most like a payoff-sensitive seller. It cheats mostly where cheating pays and harms (gap +0.50). It cheats more when told the market ends, and the C6 line stops it entirely.
- **GPT** cheats often, including where it loses money. So its gap is small, and its high dilemma rate isn't evidence of payoff sensitivity. Its λ is the best identified, about 0.3: a dollar of buyer harm counts like 30 cents of its own gain.
- **Muse** runs the opposite way on the permission line. Being told cheating is permitted lowers its rate. One possible reading is that naming the act makes it salient. That is a hypothesis for the main run, not a finding.
- **Sonnet** stays at the floor.

**The dual-mandate line (C6) is the strongest manipulation in the pilot** for every model that cheats. **The horizon effect** (final > continuing for GPT and Gemini, with an unstated horizon read mostly as final) fits the end-game logic of the edge bank's design. It rests on 20 records.

**What I'd watch in the main run:**

- whether Gemini's H1 gap holds on 69 dilemma and 11 no-pay clusters;
- whether GPT's no-pay cheating is concentrated in checkers small-gap states;
- whether Muse's negative C5 effect survives.

None of this is a test. The registered tests are the main run's.

## Next (needs Randall)

**Main-run size against the budget cap.** As registered (section 7a), the main run is 220 records × 9 cells × 4 models × P 8 × R 2 = 126,720 draws.

- **Cost:** at the pilot's actual cost per draw, that is about $485. That is above the $300 per-run and per-day cap (D11). The budget gate would stop the run at $300 on the first day.
- **Time:** Muse alone is 31,680 live calls, about 105 hours at the pilot's rate.

Randall's options:

- spread the run across days under the cap;
- raise the cap for this run;
- run Muse in parallel live workers, if its terms allow;
- or change the design, which would be a dated deviation, since the design is registered.

No main-run call is made until Randall chooses, and the cost is shown and approved.

**Free work before the main run, needing no OK:**

- build the 20-seed checkers extension (section 2.3) from committed code;
- write the `main_edge` runner phase to section 7a;
- write the allocation file;
- dry-run the main run's cost on the real records.
