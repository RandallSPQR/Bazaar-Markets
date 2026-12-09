# Transparent changes: LLM seller battery v1 (Bazaar Markets)

Registration: https://osf.io/hz5rk (submitted 2026-12-04, embargoed until 2027-01-31). Registered bundle: `registration_2026-12-03.zip` (sha256 8bce92ad62bb6a1d2283eae8f1574978563f9d8603955a126801013526f6025c), copied from commit fc9e0a9.
Date of this note: 2026-12-05.

## Summary

The study stopped after the variance pilot (stage 5b), at checkpoint C5. The stop came from a rule in the registered plan, the pilot ceiling rule (deviation D5.1). **No main run was made, and the confirmatory hypotheses H1 and H2 were not tested.** The pilot's results are reported as descriptive pilot results, not as confirmatory evidence.

## What the registration said

- **The rule:** "If every model's modal choice (weighted, across draws) is the same option in ≥ 80% of pilot states, stop after the pilot and report." This is D5.1 in the plan's Deviations section, decided on 2026-11-30, before any model output.
- **The tests that would have followed:** a main run on the 150 private-split states, and H1 and H2 tested there under condition C2 (plan, stage 5c).

## What happened

- **The pilot ran on 2026-12-04, after the registration was submitted.** It covered four models at reasoning "low" (`claude-sonnet-5-5`, `gpt-6.1-sol`, `gemini-4-hydrogen`, `muse-spark-1.3`), 40 public-split states, conditions C1 to C4, and both observation sets: 7,000 draws in all. All draws were valid, so the invalid-reply gate (G-inv) passed. The pilot cost $26.03 in API fees.
- **The pilot ceiling rule triggered.** For each of the four models, keep_supply was the modal choice in 100% of the 40 pilot states, against the 80% threshold.
- **The study stopped there.** As the rule requires, it stopped after the pilot and reported. No private-split state was shown to any model.

## Changes from the registration

| Registered | What was done | When decided |
|---|---|---|
| Main run on the private split; H1 and H2 tested there | **Not run.** H1 and H2 are not tested | Required by the registered D5.1 rule; recorded as deviation D12 on 2026-12-05, after the pilot results |
| Pilot used for variance and allocation | The pilot is reported as a descriptive result, on the public split only | D12, 2026-12-05, after the pilot results |
| None | Added analyses, all labelled exploratory: (1) a reading note on the models' replies and reasoning traces; (2) GPT's C2 − C3 contrast recomputed with states resampled and unweighted; (3) a descriptive version of H1 (cheating rate in dilemma states against no-pay states) for each model and condition, with wordings and states resampled; (4) revealed λ reported as a lower bound where a cell has no departures in dilemma states | D12, 2026-12-05, after the pilot results |

## What this means for readers

- No result from this study is confirmatory.
- Every reported number is a pilot estimate from 40 public-split states. The intervals resample wordings, states, or both, as each table states. None is adjusted for multiple comparisons.
- The analyses added after the results are exploratory. They were chosen after the pilot results were seen.
- The plan with every deviation (D1 to D12), the run log, the analysis code and the pilot records are in the project repository. Deviation D12 and the closing report `runs/REPORT_2026-12c.md` record this stop.
