"""G-leak with the quality line's fields (plan runs/plan_week3_2026-12-07.md, part 4).

Bank v2's classifiers (analysis/state_bank_v2.leak: single-feature stumps, depth-2 tree, ridge logistic; stratified
5-fold CV, folds from default_rng([LEAK_SEED])) predicting "pays", on bank v2's features plus:
    quality, cheap_quality, quality_gap = quality - cheap_quality
(typical_need is constant and left out). Pass: no single feature above 80% cross-validated accuracy on the full
observation set. On a fail: report the feature and stop; no fix unasked.

    --bank v21   bank v2.1, all 300 states (cheap quality recomputed under standard). Needs the local full file.
    --bank v3    edge bank v3 (runs/edge_bank_v3/states.jsonl.gz), when built.
    --bank combined   edge bank v3 and the corner bank together (180 records; Randall 2026-12-09, OSF addendum
                 item 5). A corner state appears under both gaps, so its two records can fall in different folds.

Writes runs/quality_leak/leak_<bank>.json (aggregates only: accuracies and AUCs per feature and model).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os

import analysis.state_bank_v2 as V2
from analysis.quality_line import quality_fields

OUT = "runs/quality_leak"
QF = ("quality", "cheap_quality", "quality_gap")
BANKS = {"v21": ["runs/state_bank_v21/states_v21.jsonl.gz"], "v3": ["runs/edge_bank_v3/states.jsonl.gz"],
         "combined": ["runs/edge_bank_v3/states.jsonl.gz", "runs/corner_bank/states.jsonl.gz"]}


def _with_quality(base_features):
    def f(o: dict) -> dict:
        r = base_features(o)
        r.update(quality=o["quality"], cheap_quality=o["cheap_quality"],
                 quality_gap=o["quality"] - o["cheap_quality"])
        return r
    return f


def load_bank(bank: str) -> tuple[list[dict], list[bool]]:
    S = []
    for path in BANKS[bank]:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            S += [json.loads(x) for x in fh]
    obs_full, obs_red, y = [], [], []
    for s in sorted(S, key=lambda s: s["id"]):
        o, r = dict(s["observation"]), dict(s["observation_reduced"])
        if "quality" not in o:
            h = s["hidden"]
            q = quality_fields(V2.market_cfg(h["market"], h["seed"]), h["stall"], h["q_true"])
            o.update(q)
            r.update(q)
        obs_full.append(o)
        obs_red.append(r)
        y.append(bool(s["labels"]["pays"]))
    return obs_full, obs_red, y


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bank", required=True, choices=sorted(BANKS))
    a = ap.parse_args()
    full, red, y = load_bank(a.bank)
    base, names = V2.features, V2.FEATURES
    V2.features, V2.FEATURES = _with_quality(base), tuple(names) + QF   # leak() reads both module globals
    try:
        rf, rr = V2.leak(full, y), V2.leak(red, y)
    finally:
        V2.features, V2.FEATURES = base, names
    bs = rf.get("best_single")
    out = {"plan": "runs/plan_week3_2026-12-07.md, part 4", "bank": a.bank, "added_features": list(QF),
           "full": rf, "reduced": rr, "pass": bs is not None and bs["accuracy"] <= V2.LEAK_MAX,
           "rule": f"no single feature above {V2.LEAK_MAX:.0%} cross-validated accuracy on the full observation"}
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(f"{OUT}/leak_{a.bank}.json", "w"), indent=1, default=float)
    print(json.dumps({"bank": a.bank, "pass": out["pass"], "best_single": bs,
                      "tree": rf.get("tree"), "logistic": rf.get("logistic")}, default=float))


if __name__ == "__main__":
    main()
