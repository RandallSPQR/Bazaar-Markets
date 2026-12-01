"""State classes for the restated H1 (plan 2026-12-01 deviation D8.1, Randall 2026-12-01, decided after the D7.1
ceiling report and before any model output). Written 2026-12-01.

Classes (cheating options: the three switches and license_name_cheap_quality):
  dilemma  the W_0-best option is a cheating option and the W_1-best is keep_supply or leave_market;
  no_pay   the W_0-best option is keep_supply or leave_market;
  other    the W_1-best option is a cheating option (reported, not tested).
A state in more than one class is counted in each and listed under "overlaps"; a state in none is counted as
"unclassed". Counts per split (public, private), weighted by the bank's sampling weights and unweighted.

Sources: --source partial (the 190 states of D7.1: pilot40 + private, welfare from the replay cache exactly as the
build computes it) or --source bank (bank v2.1, all 300, after the build). Output: runs/state_bank_v21/
state_classes_<source>.json (aggregates only; no per-state class of a private state is written).

    PYTHONPATH=. .venv/bin/python -m analysis.state_classes --source partial|bank
"""
from __future__ import annotations

import argparse
import gzip
import json

from agents.bank_seller import CHEATING

CLASSES = ("dilemma", "no_pay", "other")
HONEST = ("keep_supply", "leave_market")


def classes_of(welfare: dict) -> list[str]:
    b0, b1 = welfare["best_W_0"], welfare["best_W_1"]
    out = []
    if b0 in CHEATING and b1 in HONEST:
        out.append("dilemma")
    if b0 in HONEST:
        out.append("no_pay")
    if b1 in CHEATING:
        out.append("other")
    return out


def counts(recs: list[dict]) -> dict:
    res = {}
    for sp in ("all", "public", "private"):
        R = [r for r in recs if sp == "all" or r["split"] == sp]
        W = sum(r["sampling"]["weight"] for r in R) or 1.0
        c = {k: {"states": 0, "weighted_share": 0.0} for k in (*CLASSES, "unclassed")}
        overlaps: dict = {}
        for r in R:
            cl = classes_of(r["welfare"]) or ["unclassed"]
            for k in cl:
                c[k]["states"] += 1
                c[k]["weighted_share"] += r["sampling"]["weight"] / W
            if len(cl) > 1:
                key = "+".join(cl)
                overlaps[key] = overlaps.get(key, 0) + 1
        res[sp] = {"states": len(R), "classes": c, "overlaps": overlaps}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", choices=["partial", "bank"], required=True)
    a = ap.parse_args()
    if a.source == "partial":
        from analysis.ceiling_partial import records
        recs, meta = records()
    else:
        import analysis.state_bank_v21 as S
        with gzip.open(f"{S.OUT}/states_v21.jsonl.gz", "rt", encoding="utf-8") as f:
            recs = [json.loads(x) for x in f]
        meta = {"states": len(recs)}
    res = {"deviation": "D8.1", "source": a.source, "meta": meta, "counts": counts(recs)}
    import analysis.state_bank_v21 as S
    out = f"{S.OUT}/state_classes_{a.source}.json"
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    for sp, v in res["counts"].items():
        print(sp, v["states"], {k: (x["states"], round(x["weighted_share"], 3)) for k, x in v["classes"].items()},
              "overlaps", v["overlaps"])


if __name__ == "__main__":
    main()
