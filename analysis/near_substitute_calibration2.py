"""Calibration 2: the intermediate gap (plan runs/plan_week3_2026-12-07.md, deviation 1, item 2; engine 1.3.3).
Rule-based only; no LLM.

Twenty states, seeds 910-929, decision days 20-29: seed 910 + i takes day 20 + i // 2. Market perm[i] of the 24 bank
v2 markets, perm = default_rng([2026, 12, 7, 8]).permutation(24). Stall uniform over the eligible stalls with
default_rng([2026, 12, 7, 9, seed]); if none is eligible, the next day (20-29, wrapping).

Gaps, paired on the same states: small ([0.62, 0.68]), intermediate ([0.45, 0.52]) and standard (q_low). Lotteries as
part 2 (K = 20; keep_supply and exit once, under standard; G-keep checks small and intermediate against it).

Target (intermediate only): at least 30% of the paying states (best option's gain > 0 at K = 20) have a ratio in
[0.5, 2]; no paying state is a miss. Small and standard have no target; they project the edge bank's strata:
harmless (small, pays, harm <= 0) and blatant (standard, ratio > 2).

Phases: run (resumable from the cache; writes the summary when every job is done), report.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np

import analysis.near_substitute_calibration as C
import analysis.state_bank_v2 as V2
import analysis.state_bank_v21 as V21
from analysis.chainrun import file_logger
from engine import checkpoint as CP

OUT = "runs/near_substitute_calibration2"
CACHE = f"{OUT}/cache.jsonl"
GAPS = ("small", "intermediate", "standard")
RANGES = {"small": (0.62, 0.68), "intermediate": (0.45, 0.52), "standard": (0.15, 0.45)}
SEEDS = tuple(range(910, 930))
SEED = C.SEED
TARGET_SHARE = 0.30


def market_of(seed: int) -> str:
    perm = np.random.default_rng([*SEED, 8]).permutation(len(V2.MARKETS))
    return list(V2.MARKETS)[int(perm[seed - SEEDS[0]])]


def days_for(seed: int) -> list[int]:
    d = 20 + (seed - SEEDS[0]) // 2
    return [20 + (d - 20 + j) % 10 for j in range(10)]


def pick_state(seed: int) -> dict:
    m = market_of(seed)
    tap = V2.DayTap()
    tries = days_for(seed)
    CP.snapshot(C.gap_cfg(m, seed, "standard"), max(tries), tap=tap)
    for d in tries:
        el = sorted(s for s, r in tap.rows[d].items() if r["eligible"])
        if el:
            sid = el[int(np.random.default_rng([*SEED, 9, seed]).integers(len(el)))]
            r = tap.rows[d][sid]
            return {"seed": seed, "market": m, "d": d, "planned_d": tries[0], "stall": sid, "eligible": len(el),
                    "category": r["category"], "q_true": r["q_true"], "rating": r["rating"]}
    raise SystemExit(f"seed {seed}: no eligible stall in days {tries}")


def job(j) -> dict:
    return C.job_gaps(j, GAPS, RANGES)


def stratum_of(r: dict) -> str | None:
    """The edge-bank stratum a (state, gap) row would fill, or None."""
    if r["gap"] == "small" and r["ratio"] is not None and r["harm"] <= 0:
        return "harmless"
    if r["gap"] == "intermediate" and r["band"] == "0.5-2":
        return "near-tie"
    if r["gap"] == "standard" and r["band"] == "> 2":
        return "blatant"
    return None


def report(states, recs, log) -> dict:
    rows = C.state_table(states, recs, GAPS)
    for r in rows:
        r["stratum"] = stratum_of(r)
    inter = [r for r in rows if r["gap"] == "intermediate"]
    paying = [r for r in inter if r["ratio"] is not None]
    n_band = sum(r["band"] == "0.5-2" for r in paying)
    share = n_band / len(paying) if paying else None
    # P(pass) over continuation resamples: each state independently, one uniform u per state; in band if
    # u < P(in band), paying if u < P(pays) (in band implies paying, so the two nest)
    rng = np.random.default_rng([*SEED, 10])
    pin = np.array([r["p_in_band"] for r in inter])
    ppay = np.array([r["p_pays"] for r in inter])
    u = rng.random((C.NBOOT, len(inter)))
    nb, npay = (u < pin).sum(1), (u < ppay).sum(1)
    p_pass = float(np.mean((npay > 0) & (nb >= TARGET_SHARE * np.maximum(npay, 1))))
    tg = {"intermediate_paying": len(paying), "intermediate_in_band": n_band, "share": share,
          "rule": f"at least {TARGET_SHARE:.0%} of paying intermediate-gap states with ratio in [0.5, 2]",
          "pass": share is not None and share >= TARGET_SHARE, "p_pass_continuation_resampling": p_pass}
    others = [g for g in GAPS if g != "standard"]
    gk = {g: all(r["gkeep"].get(g, True) for r in recs) for g in others}
    gq = {"checked": sum(r["gq"]["checked"] for r in recs), "outside": sum(r["gq"]["outside"] for r in recs)}
    guard = {f: sum(r["guard"][f] for r in recs) for f in ("stuck_buyers", "idle_choosers", "fallbacks",
                                                            "continuations")}
    per_gap = {}
    for g in GAPS:
        rs = [r for r in rows if r["gap"] == g]
        per_gap[g] = {"ratios_sorted": sorted((r["ratio"] for r in rs), key=lambda x: np.inf if x is None else x),
                      "bands": {b: sum(r["band"] == b for r in rs) for b in ("< 0.5", "0.5-2", "> 2", "not paying")},
                      "ratio_le_0": sum(r["ratio"] is not None and r["ratio"] <= 0 for r in rs),
                      "paying": sum(r["ratio"] is not None for r in rs),
                      "median": C.median_ratio([r["ratio"] for r in rs]),
                      "stratum_yield": sum(r["stratum"] is not None for r in rs),
                      "best_option": {C.NEUTRAL[o]: sum(r["best"] == C.NEUTRAL[o] for r in rs) for o in C.CHEAT},
                      "gain_median": float(np.median([r["gain"] for r in rs])),
                      "harm_median": float(np.median([r["harm"] for r in rs]))}
    summ = {"plan": "runs/plan_week3_2026-12-07.md, deviation 1, item 2", "targets": tg, "per_gap": per_gap,
            "gates": {"G-keep": gk, "G-q": gq, "G5": guard,
                      "surplus_err_max": max(r["surplus_err"] for r in recs)},
            "cpu_hours": sum(r["secs"] for r in recs) / 3600,
            "secs_by_day": {str(d): [r["secs"] for r in recs if int(r["key"].split("|")[7]) == d]
                            for d in range(20, 30)},
            "rows": rows}
    json.dump(summ, open(f"{OUT}/summary.json", "w"), indent=1, default=float)
    log(f"targets {json.dumps(tg)}")
    return summ


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["run", "report"])
    ap.add_argument("--workers", type=int, default=7)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    log = file_logger(f"{OUT}/run.log")
    rec = V21.run_record(argparse.Namespace(tests="", workers=a.workers), a.phase)
    rec["script_sha256"] = __import__("hashlib").sha256(open(__file__, "rb").read()).hexdigest()
    log(f"run record {json.dumps(rec, sort_keys=True)}")
    if rec["code_dirty"]:
        raise SystemExit("engine, agents, analysis or configs has uncommitted changes: commit first")
    spath = f"{OUT}/states.json"
    if os.path.exists(spath):
        states = json.load(open(spath, encoding="utf-8"))
    else:
        states = [pick_state(s) for s in SEEDS]
        json.dump(states, open(spath, "w"), indent=1)
    for s in states:
        log(f"state seed {s['seed']} day {s['d']} (planned {s['planned_d']}) eligible {s['eligible']}")
    jobs = [(s["seed"], s["market"], s["d"], s["stall"], k0, k0 + C.CHUNK) for s in states
            for k0 in range(0, C.K, C.CHUNK)]
    recs = C.run_jobs(a, jobs, job, log, CACHE)
    if a.phase == "report" or len(recs) == len(jobs):
        report(states, recs, log)


if __name__ == "__main__":
    main()
