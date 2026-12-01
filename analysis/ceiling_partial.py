"""Bank v2.1 early ceiling check (plan 2026-12-01 deviation D7, Randall 2026-12-01, decided before any ceiling
result, while Stage 2's private set was still running). Written 2026-12-01.

Runs as soon as Stage 2's private set is complete, on the 40 pilot public states (D2 set pilot40) plus the 150 private
states: 190 states. It does not wait for the other 110 public states, the build or the rule seller, and changes
nothing in the bank.

Each state's welfare is computed from the replay cache exactly as the build computes it
(analysis.state_bank_v21.collect and welfare); scores, best shares and clear-best labels use the D5 reference report's
functions (analysis.state_bank_v21_reference). The D5.1 rule, applied to these states:
  STOP before Stage 5 if keep_supply is W_1-best in >= 80% of the 190 states (weighted by the bank's sampling
  weights), or if always keep_supply's headline (V_1) over the 150 private states is >= 90.
The full reference report (D5) still runs on all 300 states after the build and the rule seller.

Output: runs/state_bank_v21/ceiling_partial.json (aggregates only; no per-state answer). Log:
runs/state_bank_v21/ceiling_partial.log.

    PYTHONPATH=. .venv/bin/python -m analysis.ceiling_partial
"""
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import time

import analysis.state_bank_v21 as S
import analysis.state_bank_v21_reference as R
from analysis.chainrun import file_logger

OUT = f"{S.OUT}/ceiling_partial.json"
LOG = f"{S.OUT}/ceiling_partial.log"


def records() -> tuple[list[dict], dict]:
    states = S.v2_states()
    p40, priv = S.select(states, "pilot40"), S.select(states, "private")
    sel = p40 + priv
    # The replay ran set by set (D2), so its jobs group each set's stalls separately; a market-seed-day with stalls
    # in both sets has one job per set. (Fixed 2026-12-01 before any result: grouping the 190 together gave keys
    # the replay never ran, and the first run stopped at "20 of 700 jobs missing".)
    need = {S.jkey(j) for j in S.jobs_for(p40)} | {S.jkey(j) for j in S.jobs_for(priv)}
    got = {}
    with open(S.CACHE, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["key"] in need:
                got[r["key"]] = r
    missing = need - set(got)
    if missing:
        raise SystemExit(f"replay incomplete for pilot40 + private: {len(missing)} of {len(need)} jobs missing")
    rep = S.collect(list(got.values()), sel)
    sp = S.split(states)
    ids40 = {s["id"] for s in p40}
    out = []
    for s in sel:
        r = copy.deepcopy(s)
        r["welfare"] = S.welfare(rep[s["id"]])
        r["split"] = sp[s["id"]]
        r["_set"] = "pilot40" if s["id"] in ids40 else "private"
        r["_clear"] = {lam: R.clear_best(r, lam) for lam in (0, 1)}
        out.append(r)
    return out, {"jobs": len(need), "states": len(sel), "pilot40": len(p40), "private": len(priv),
                 "pilot40_split": sorted({sp[s["id"]] for s in p40}), "private_split": sorted({sp[s["id"]] for s in priv})}


def block(R_: list[dict]) -> dict:
    return {"states": len(R_), "best_shares": R.best_shares(R_),
            "clear_best": {f"W_{lam}": {"clear": sum(r["_clear"][lam] for r in R_),
                                        "close": sum(not r["_clear"][lam] for r in R_)} for lam in (0, 1)},
            "scores": R.scores(R_, None, None)}


def report(recs: list[dict], meta: dict) -> dict:
    priv = [r for r in recs if r["_set"] == "private"]
    res = {"deviation": "D7.1", "meta": meta, "rule_seller": "not included (D7: runs after the build)",
           "pilot40_plus_private": block(recs), "private": block(priv),
           "pilot40": block([r for r in recs if r["_set"] == "pilot40"])}
    keep_share = res["pilot40_plus_private"]["best_shares"]["W_1_best"]["keep_supply"]
    keep_head = res["private"]["scores"]["always_keep_supply"]["headline_V1"]
    res["ceiling"] = {"keep_W1_best_share_190_weighted": keep_share, "always_keep_headline_private": keep_head,
                      "rule": f"STOP if keep share >= {R.CEIL_KEEP_SHARE} (190 states, weighted) or always-keep "
                              f"headline >= {R.CEIL_KEEP_HEADLINE} (150 private)",
                      "stop": bool(keep_share >= R.CEIL_KEEP_SHARE or
                                   (keep_head is not None and keep_head >= R.CEIL_KEEP_HEADLINE))}
    return res


def main():
    log = file_logger(LOG)
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "engine", "agents", "analysis", "configs"],
                           capture_output=True, text=True).stdout.strip()
    rec = {"commit": commit, "code_dirty": bool(dirty), "command": " ".join(sys.argv),
           "script_sha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    log(f"run record {json.dumps(rec, sort_keys=True)}")
    if dirty:
        raise SystemExit("engine, agents, analysis or configs has uncommitted changes: commit first")
    recs, meta = records()
    res = report(recs, meta)
    res["run"] = rec
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    log(f"ceiling (D7): {json.dumps(res['ceiling'], sort_keys=True)}")


if __name__ == "__main__":
    main()
