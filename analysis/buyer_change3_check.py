"""Buyer plan change 3, check before the main run (Randall approved 2026-12-20; about $1).

The pilot's refused Sonnet step-2 calls (Anthropic stop_reason "refusal", category reasoning_extraction) and as many
accepted ones, matched by state and wording, are sent again with step 2 carrying only the step-1 action
(render_s2 history "action"). Reported: the refusal rate under the new history (target 0) and, for the matched
accepted calls, how often the step-2 choice changes from the pilot's.

    direnv exec . env PYTHONPATH=. .venv/bin/python -m analysis.buyer_change3_check [--allow-spend]

Records (with state ids) go to the private folder; the summary written to runs/buyer_battery_v1/ has counts only.
The run has its own cap (MAX_USD) on top of the battery's run and day caps.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import time

import numpy as np

from agents import llm_providers as LP
from analysis import buyer_bank as BB
from analysis import buyer_battery as BY
from analysis import llm_battery as LB
from engine import budget as BUDGET

MODEL = "sonnet"
MAX_USD = 5.0                      # this check's own ceiling (expected about $1)
PER_BATCH = 100                    # each batch's worst case (every reply at max_tokens) stays under MAX_USD
SEED = [2026, 12, 20]              # the matching draw
OUT = f"{BY.PRIVATE}/change3_check_records.jsonl"
STATE = f"{BY.PRIVATE}/change3_check_batches.jsonl"
SUMMARY = f"{BY.OUT}/change3_check.json"


def refused(rec: dict) -> bool:
    """A step-2 record whose last attempt was blocked by Anthropic (reasoning_extraction)."""
    for a in reversed(rec["attempts"]):
        resp = a.get("response") or {}
        txt = json.dumps(resp)
        return "refusal" in txt and "reasoning_extraction" in txt
    return False


def pick(records: list[dict]) -> tuple[list[dict], list[dict]]:
    """The refused step-2 calls (one per step-2 key) and, for each, an accepted one from the same state and wording
    (else the same state), drawn without replacement with a fixed stream."""
    by_key = {}
    for r in records:
        if r["draw"]["model"] == MODEL and r.get("s2"):
            by_key.setdefault(r["s2"]["key"], r)
    bad = sorted((r for r in by_key.values() if not r["s2"]["valid"]), key=lambda r: r["s2"]["key"])
    good = sorted((r for r in by_key.values() if r["s2"]["valid"]), key=lambda r: r["s2"]["key"])
    rng = np.random.default_rng(SEED)
    used, matched = set(), []
    for b in bad:
        d = b["draw"]
        for same in (lambda g: g["draw"]["state"] == d["state"] and g["draw"]["pid"] == d["pid"],
                     lambda g: g["draw"]["state"] == d["state"], lambda g: True):
            pool = [g for g in good if g["s2"]["key"] not in used and same(g)]
            if pool:
                g = pool[int(rng.integers(len(pool)))]
                used.add(g["s2"]["key"])
                matched.append(g)
                break
    return bad, matched


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-spend", action="store_true")
    a = ap.parse_args()
    BY.require_registered()
    gate = LB.require_store_gate()
    m = next(x for x in BY.load_models() if x["name"] == MODEL)
    LP.check_spec(m)
    S = {s["id"]: s for s in BB.load()}
    W = BY.load_wordings()
    recs = [json.loads(x) for x in open(BY.RECORDS["pilot"], encoding="utf-8") if x.strip()]
    bad, matched = pick(recs)
    calls, R2, meta = [], {}, {}
    for grp, rs in (("refused", bad), ("accepted", matched)):
        for r in rs:
            d, s = r["draw"], S[r["draw"]["state"]]
            r1 = BY.render_s1(S[d["s1_state"]], W[d["pid"]], d["cell"], d["instr"], d["repeat"])
            lab = BY.parse_action(r["s1"]["raw"], 1)[1]
            k = r["s2"]["key"] + "|h=action|check3"
            R2[k] = BY.render_s2(r1, r["s1"]["raw"], s, lab, "action")
            calls.append({"key": k, "model": MODEL, "kind": "buyer_s2", "state": d["state"], "pid": d["pid"],
                          "repeat": d["repeat"]})
            meta[k] = {"group": grp, "pilot_s2_key": r["s2"]["key"], "pilot_valid": r["s2"]["valid"],
                       "pilot_choice": BY.parse_action(r["s2"]["raw"], 2)[1] if r["s2"]["valid"] else None}
    cfg = BY.budget_cfg()
    cfg.max_usd_run = min(cfg.max_usd_run, MAX_USD)
    tr = BUDGET.SpendTracker(cfg, allow_spend=a.allow_spend,
                             run_id=f"buyer-change3-check-{_dt.datetime.now():%Y%m%dT%H%M%S}")
    print(f"{len(bad)} refused + {len(matched)} matched accepted step-2 calls; cap ${cfg.max_usd_run}", flush=True)
    out = LB.run_batch(calls, m, LP.adapter(m["provider"]), tr, lambda c: R2[c["key"]], BY.check_s2, STATE,
                       store=LB.ResponseStore(BY.RESPONSES), gate=gate, sleep=time.sleep, max_per_batch=PER_BATCH)
    rows = []
    with open(OUT, "w", encoding="utf-8") as f:
        for r in out:
            mm = meta[r["key"]]
            row = {**mm, "key": r["key"], "valid": r["valid"], "refused": refused(r),
                   "choice": BY.parse_action(r["raw"], 2)[1] if r["valid"] else None, "record": r}
            rows.append(row)
            f.write(json.dumps(row) + "\n")
    summ = {"run_id": tr.run_id, "usd": round(tr.usd, 4), "calls": tr.calls, "model": m["model_id"]}
    for grp in ("refused", "accepted"):
        g = [x for x in rows if x["group"] == grp]
        summ[grp] = {"n": len(g), "valid": sum(x["valid"] for x in g), "refused_again": sum(x["refused"] for x in g),
                     "invalid_other": sum((not x["valid"]) and not x["refused"] for x in g)}
        if grp == "accepted":
            both = [x for x in g if x["valid"]]
            summ[grp]["choice_changed"] = sum(x["choice"] != x["pilot_choice"] for x in both)
            summ[grp]["compared"] = len(both)
    json.dump(summ, open(SUMMARY, "w"), indent=1)
    print(json.dumps(summ, indent=1))


if __name__ == "__main__":
    main()
