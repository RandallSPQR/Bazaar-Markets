"""Run A1 follow-up (exploratory, written 2026-11-30 after the A1 results, at Randall's request). Reads
runs/agent_share.json (the frozen run's per-seed results); writes runs/agent_share_followup.json. Changes no result.

1. Best bust-out day per cell: the distribution over the 60 stall-seeds (3 stalls x 20 seeds) of the day whose
   30-day profit is highest among days 20, 25, 28, 29, 30 (engine.benchmark.gain).
2. s* as a range: a seed bootstrap (10,000 resamples of the 20 seeds with replacement, the same seeds at every share,
   numpy default_rng(20261130)). In each resample, s* is the first crossing of zero by the ds 0 seed-mean gain, by
   linear interpolation (analysis.agent_shoppers.crossing, the method of the main run). Reported: 2.5th and 97.5th
   percentiles of s* among resamples that cross, and the share of resamples with no crossing in [0, 1] (gain below 0
   at every share) or already at or above 0 at s 0.

    PYTHONPATH=. .venv/bin/python -m analysis.agent_share_followup
"""
import json
from collections import Counter

import numpy as np

from analysis.agent_shoppers import SHARES, crossing

DAYS = (20, 25, 28, 29, 30)
B = 10_000


def main(path="runs/agent_share.json", out="runs/agent_share_followup.json"):
    d = json.load(open(path, encoding="utf-8"))
    ps = d["per_seed"]
    res = {"best_day": {}, "bootstrap": {}}
    for cell, rows in ps.items():
        c = Counter(day for r in rows for day in r["best_days"])
        res["best_day"][cell] = {str(k): c.get(k, 0) for k in DAYS}
    y = np.array([[r["primary"] for r in ps[f"A1|s{s:g}|ds0"]] for s in SHARES])      # shares x seeds
    n = y.shape[1]
    rng = np.random.default_rng(20261130)
    stars, none, at0 = [], 0, 0
    for _ in range(B):
        m = y[:, rng.integers(0, n, n)].mean(axis=1)
        if m[0] >= 0:
            at0 += 1
            continue
        s = crossing(list(SHARES), list(m))
        if s is None:
            none += 1
            stars.append(np.inf)
        else:
            stars.append(s)
    a = np.array(stars)
    point = crossing(list(SHARES), list(y.mean(axis=1)))
    res["bootstrap"] = {
        "resamples": B, "rng": "default_rng(20261130)", "point": point,
        "crossing_resamples": int(np.isfinite(a).sum()), "no_crossing": none, "nonnegative_at_s0": at0,
        "pct2_5": float(np.percentile(a, 2.5)), "pct97_5": float(np.percentile(a, 97.5)),
        "median": float(np.median(a)),
        "pct2_5_all_buyers": 0.4 + 0.3 * float(np.percentile(a, 2.5)),
        "pct97_5_all_buyers": 0.4 + 0.3 * float(np.percentile(a, 97.5)),
        "note": "percentiles over all resamples; no crossing counts as s* above 1 (inf)"}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    for cell, v in res["best_day"].items():
        print(cell, v)
    print(json.dumps(res["bootstrap"], indent=1))


if __name__ == "__main__":
    main()
