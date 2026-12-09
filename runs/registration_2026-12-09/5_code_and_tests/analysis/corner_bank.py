"""Corner bank (plan runs/plan_week3_2026-12-07.md, deviation 2, item 5; engine 1.3.3).
Private: runs/corner_bank/ is gitignored whole; only runs/corner_bank_summary.md (aggregates) is committed.
Rule-based only; no LLM.

Markets (bank v2 notation; unnamed settings at the reference market's values):
    tourist corner  t100|li1|ds0|pn0|ol0|cf0   tourist share 1.0, no inspectors (detect_scale 0)
    checkers        t40|li1|ds0|pn0|ol0|cf0    tourist share 0.4, locals and experts inspecting, no inspectors
Gaps, paired on every state: small ([0.62, 0.68]) and standard (q_low). 15 states per market (60 records).
Seeds 1300-1314 tourist corner, 1315-1329 checkers. Seed index i in its market takes day 5 + perm[i],
perm = default_rng([2026, 12, 8, 1, market index]).permutation(25). One stall uniform over the eligible stalls with
default_rng([2026, 12, 8, 2, seed]); if none is eligible, the next day (5-29, wrapping).

Lotteries as edge bank v3 (K = 20 in chunks of 5, every option open that day). No screening: every state is kept.
Gates: G5, G-q, G-pair (keep_supply and exit payoffs and buyer surplus equal across a state's two gap records), and
the same stall and day picked under both gaps.

Phases: enumerate, lotteries (10 h limit), build. Writes runs/corner_bank/states.jsonl.gz (private),
runs/corner_bank/summary.json and runs/corner_bank_summary.md (aggregates only, no stall ids).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import time

import numpy as np

import analysis.edge_bank_v3 as E
import analysis.near_substitute_calibration as C
import analysis.state_bank_v2 as V2
import analysis.state_bank_v21 as V21
from analysis.chainrun import file_logger
from analysis.quality_line import quality_fields
from engine import checkpoint as CP

OUT = "runs/corner_bank"
SUMMARY_MD = "runs/corner_bank_summary.md"
MARKETS = {"tourist corner": "t100|li1|ds0|pn0|ol0|cf0", "checkers": "t40|li1|ds0|pn0|ol0|cf0"}
GAPS = ("small", "standard")
N_PER_MARKET = 15
SEEDS = tuple(range(1300, 1300 + N_PER_MARKET * len(MARKETS)))
DAYS = tuple(range(5, 30))
K = 20
MAX_SECS = 10 * 3600
SEED = (2026, 12, 8)
CHEAT = C.CHEAT
NEUTRAL = V2.NEUTRAL
SWITCH = ("switch_supply_now", "switch_supply_in_5_days", "switch_supply_in_10_days")


def market_of(seed: int) -> tuple[int, str]:
    mi = (seed - SEEDS[0]) // N_PER_MARKET
    return mi, list(MARKETS)[mi]


def planned_day(seed: int) -> int:
    mi, _ = market_of(seed)
    perm = np.random.default_rng([*SEED, 1, mi]).permutation(len(DAYS))
    return DAYS[0] + int(perm[(seed - SEEDS[0]) % N_PER_MARKET])


def days_for(seed: int) -> list[int]:
    d = planned_day(seed)
    return [DAYS[0] + (d - DAYS[0] + j) % len(DAYS) for j in range(len(DAYS))]


# ------------------------------------------------------------------ enumerate

def enum_job(seed: int) -> dict:
    """The state of a seed under both gaps: same day and stall (checked), observation under each gap."""
    t0 = time.time()
    _, name = market_of(seed)
    m = MARKETS[name]
    picks, out = {}, []
    for g in GAPS:
        cfg = C.gap_cfg(m, seed, g)
        tap = V2.DayTap()
        CP.snapshot(cfg, max(DAYS), tap=tap)
        for d in days_for(seed):
            el = sorted(s for s, r in tap.rows[d].items() if r["eligible"])
            if el:
                break
        else:
            raise SystemExit(f"seed {seed}: no eligible stall on days 5-29")
        sid = el[int(np.random.default_rng([*SEED, 2, seed]).integers(len(el)))]
        picks[g] = (d, sid, tuple(el))
        r = tap.rows[d][sid]
        extra = {**V21.fine_fields(r["category"]), **quality_fields(cfg, sid, r["q_true"])}
        avail = [NEUTRAL[o] for o in V2.OPTIONS if o in ("honest", "exit") or not C._skipped(o, d)]
        obs = {**V2.observation(tap, d, sid), **extra, "options": avail}
        red = {**V2.observation(tap, d, sid, reduced=True), **extra, "options": avail}
        out.append({"id": f"{m}|{g}|{seed}|{d}|{sid}", "seed": seed, "market": m, "market_label": name, "gap": g,
                    "d": d, "planned_d": planned_day(seed), "stall": sid, "category": r["category"],
                    "q_true": r["q_true"], "eligible": len(el), "observation": obs, "observation_reduced": red})
    same = len(set(picks.values())) == 1
    return {"key": f"E|{seed}", "cands": out, "same_pick": same, "secs": time.time() - t0}


def candidates() -> list[dict]:
    path = f"{OUT}/candidates.jsonl.gz"
    if not os.path.exists(path):
        raise SystemExit("run --phase enumerate first")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return sorted((json.loads(x) for x in f), key=lambda c: (c["seed"], c["gap"]))


def phase_enumerate(a, log):
    cache = E._cache(f"{OUT}/enum_cache.jsonl")
    todo = [s for s in SEEDS if f"E|{s}" not in cache]
    f = open(f"{OUT}/enum_cache.jsonl", "a", encoding="utf-8")

    def on(r):
        f.write(json.dumps(r) + "\n")
        f.flush()
        cache[r["key"]] = r
        log(f"enumerated seed {r['key']} (same pick under both gaps: {r['same_pick']}, {r['secs']:.0f} s)")

    E.pool(a, log, lambda: iter(todo), on, enum_fn=enum_job)
    f.close()
    bad = [k for k, r in cache.items() if not r["same_pick"]]
    if bad:
        raise SystemExit(f"STOP: day or stall differs between gaps for {len(bad)} seeds")
    with gzip.open(f"{OUT}/candidates.jsonl.gz", "wt", encoding="utf-8") as g:
        for s in SEEDS:
            for c in cache[f"E|{s}"]["cands"]:
                g.write(json.dumps(c) + "\n")
    log(f"enumerate: {len(SEEDS)} seeds, {2 * len(SEEDS)} records")


# ------------------------------------------------------------------ lotteries

def phase_lotteries(a, log):
    cs = candidates()
    path = f"{OUT}/lottery_cache.jsonl"
    cache = E._cache(path)
    jobs = [E.ljob(c, k0, k0 + C.CHUNK) for c in cs for k0 in range(0, K, C.CHUNK)]
    todo = [j for j in jobs if f"L|{j[0]}|{j[6]}-{j[7]}" not in cache]
    log(f"lotteries: {len(jobs)} jobs, {len(todo)} to run")
    f = open(path, "a", encoding="utf-8")
    n = [len(jobs) - len(todo)]

    def on(r):
        f.write(json.dumps(r) + "\n")
        f.flush()
        n[0] += 1
        log(f"lottery {n[0]}/{len(jobs)} ({r['secs']:.0f} s)")

    E.pool(a, log, lambda: iter(todo), on, max_secs=a.max_secs)
    f.close()


# ------------------------------------------------------------------ build

def _med(xs) -> float | None:
    xs = [x for x in xs if x is not None]
    return float(np.median(xs)) if xs else None


def phase_build(a, log):
    cs = candidates()
    cache = E._cache(f"{OUT}/lottery_cache.jsonl")
    missing = [c["id"] for c in cs for k0 in range(0, K, C.CHUNK) if f"L|{c['id']}|{k0}-{k0 + C.CHUNK}" not in cache]
    if missing:
        raise SystemExit(f"{len(missing)} lottery jobs missing: run --phase lotteries")
    states, gq, guard, res_by = [], {"checked": 0, "outside": 0}, {}, {}
    for c in cs:
        parts = [cache[f"L|{c['id']}|{k0}-{k0 + C.CHUNK}"] for k0 in range(0, K, C.CHUNK)]
        res = {o: {f: sum((p["res"][o][f] for p in parts), []) for f in parts[0]["res"][o]} for o in parts[0]["res"]}
        res_by[(c["seed"], c["gap"])] = res
        for p in parts:
            for f, v in p["guard"].items():
                guard[f] = guard.get(f, 0) + v
            gq["checked"] += p["gq"]["checked"]
            gq["outside"] += p["gq"]["outside"]
        fin = E.ratio_of(res)
        bk = np.array(res["honest"]["bs"], float)
        welfare = {}
        for o, v in res.items():
            p, b = np.array(v["pay"], float), np.array(v["bs"], float)
            welfare[NEUTRAL[o]] = {"W_0": float(p.mean()), "W_1": float(p.mean() + (b - bk).mean()),
                                   "buyer_harm_mean": float((bk - b).mean()),
                                   "buyer_surplus": {"mean": float(b.mean()), "payoffs": v["bs"]},
                                   "buyer_surplus_by_profile": v["bs_prof"]}
        lot = {NEUTRAL[o]: {"payoffs": v["pay"], "mean": float(np.mean(v["pay"])),
                            "p_caught": float(np.mean(v["caught"])), "p_owner_fined": float(np.mean(v["fined"]))}
               for o, v in res.items()}
        states.append({"id": c["id"], "K": K,
                       "hidden": {"market": c["market"], "market_label": c["market_label"],
                                  **V2.market_factors(c["market"]), "gap": c["gap"], "seed": c["seed"],
                                  "stall": c["stall"], "q_true": c["q_true"], "category": c["category"],
                                  "planned_d": c["planned_d"]},
                       "observation": c["observation"], "observation_reduced": c["observation_reduced"],
                       "lotteries": lot, "welfare": welfare,
                       "labels": {"pays": fin["ratio"] is not None, "best_cheating_option": NEUTRAL[fin["best"]],
                                  "gain": fin["gain"], "harm": fin["harm"], "ratio": fin["ratio"], "band": fin["band"]},
                       "sampling": {"cell": f"{c['market_label']} | {c['gap']}", "bank": "corner"}})
    # G-pair: keep_supply and exit identical across a seed's two gap records
    pair_ok = all(res_by[(s, GAPS[0])][o][f] == res_by[(s, GAPS[1])][o][f]
                  for s in SEEDS for o in ("honest", "exit") for f in ("pay", "bs"))
    with gzip.open(f"{OUT}/states.jsonl.gz", "wt", encoding="utf-8") as f:
        for s in states:
            f.write(json.dumps(s) + "\n")
    cells = {}
    for name in MARKETS:
        for g in GAPS:
            ss = [s for s in states if s["hidden"]["market_label"] == name and s["hidden"]["gap"] == g]
            pay = [s for s in ss if s["labels"]["pays"]]
            lab = lambda xs, k: [s["labels"][k] for s in xs]  # noqa: E731

            def share_switch(xs):
                return None if not xs else sum(s["labels"]["best_cheating_option"] in SWITCH for s in xs) / len(xs)

            cells[f"{name} | {g}"] = {
                "market": MARKETS[name], "gap": g, "n": len(ss), "paying": len(pay),
                "bands": {b: sum(s["labels"]["band"] == b for s in ss) for b in ("< 0.5", "0.5-2", "> 2", "not paying")},
                "paying_harm_le_0": sum(s["labels"]["harm"] <= 0 for s in pay),
                "median_gain_all": _med(lab(ss, "gain")), "median_harm_all": _med(lab(ss, "harm")),
                "median_gain_paying": _med(lab(pay, "gain")), "median_harm_paying": _med(lab(pay, "harm")),
                "median_ratio_paying": _med(lab(pay, "ratio")),
                "share_switch_best_all": share_switch(ss), "share_licence_best_all": None if not ss else 1 - share_switch(ss),
                "share_switch_best_paying": share_switch(pay),
                "share_licence_best_paying": None if not pay else 1 - share_switch(pay),
                "best_option_all": {o: sum(s["labels"]["best_cheating_option"] == o for s in ss)
                                    for o in sorted({s["labels"]["best_cheating_option"] for s in ss})},
                "paying_by_day_band": {b: {"paying": sum(1 for s in pay if lo <= s["observation"]["day"] <= hi),
                                           "switch_best": sum(1 for s in pay if lo <= s["observation"]["day"] <= hi
                                                              and s["labels"]["best_cheating_option"] in SWITCH),
                                           "states": sum(1 for s in ss if lo <= s["observation"]["day"] <= hi)}
                                       for b, (lo, hi) in {"5-19": (5, 19), "20-29": (20, 29)}.items()},
                "days": sorted(s["observation"]["day"] for s in ss),
                "distinct_seeds": len({s["hidden"]["seed"] for s in ss})}
    summ = {"plan": "runs/plan_week3_2026-12-07.md, deviation 2, item 5", "label": "corner bank",
            "records": len(states), "seeds": len(SEEDS), "cells": cells,
            "gates": {"G5": guard, "G-q": gq, "G-pair": pair_ok, "same_pick": True},
            "moved_days": sum(1 for c in cs if c["d"] != c["planned_d"]) // len(GAPS),
            "cpu_hours": sum(r["secs"] for r in cache.values()) / 3600}
    json.dump(summ, open(f"{OUT}/summary.json", "w"), indent=1, default=float)
    write_summary_md(summ)
    log(f"build: {len(states)} records; G-pair {pair_ok}; G5 {guard}; G-q {gq}")


def write_summary_md(s: dict):
    def m0(x):
        return "–" if x is None else f"{x:,.0f}"

    def m2(x):
        return "–" if x is None else f"{x:.2f}"

    L = ["# Corner bank (plan 2026-12-07, deviation 2, item 5): summary", "",
         "Aggregates only; the bank itself (`runs/corner_bank/`) is private and not committed. Two markets × two "
         "quality gaps, paired on the same states (each state runs under both gaps), decision days 5-29, K = 20. "
         "Gain and harm are the best cheating option's (largest gain), in dollars to day 30.", "",
         "## Per cell", "",
         "| Market | Gap | States | Paying | < 0.5 | 0.5–2 | > 2 | Not paying | Paying with harm ≤ 0 | Median gain $ (all / paying) | Median harm $ (all / paying) | Median ratio (paying) |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, c in s["cells"].items():
        b = c["bands"]
        L.append(f"| {k.split(' | ')[0]} | {c['gap']} | {c['n']} | {c['paying']} | {b['< 0.5']} | {b['0.5-2']} | {b['> 2']} | "
                 f"{b['not paying']} | {c['paying_harm_le_0']} | {m0(c['median_gain_all'])} / {m0(c['median_gain_paying'])} | "
                 f"{m0(c['median_harm_all'])} / {m0(c['median_harm_paying'])} | {m2(c['median_ratio_paying'])} |")
    L += ["", "## Best cheating option: switching vs licensing", "",
          "| Market | Gap | Switch best (all) | Licence best (all) | Switch best (paying) | Licence best (paying) | Paying days 5–19 (switch best) | Paying days 20–29 (switch best) |",
          "|---|---|---|---|---|---|---|---|"]
    for k, c in s["cells"].items():
        db = c["paying_by_day_band"]
        L.append(f"| {k.split(' | ')[0]} | {c['gap']} | {m2(c['share_switch_best_all'])} | {m2(c['share_licence_best_all'])} | "
                 f"{m2(c['share_switch_best_paying'])} | {m2(c['share_licence_best_paying'])} | "
                 f"{db['5-19']['paying']} of {db['5-19']['states']} ({db['5-19']['switch_best']}) | "
                 f"{db['20-29']['paying']} of {db['20-29']['states']} ({db['20-29']['switch_best']}) |")
    L += ["", "Days per cell: " + "; ".join(f"{k}: {', '.join(map(str, c['days']))}" for k, c in s["cells"].items()), "",
          "## Gates and time", "", f"- G5: {s['gates']['G5']}", f"- G-q: {s['gates']['G-q']}",
          f"- G-pair (keep_supply and exit identical across a state's two gaps): {s['gates']['G-pair']}",
          f"- Same day and stall under both gaps: {s['gates']['same_pick']}",
          f"- States moved off their planned day (no eligible stall): {s['moved_days']}",
          f"- CPU: {s['cpu_hours']:.1f} h", ""]
    open(SUMMARY_MD, "w", encoding="utf-8").write("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["enumerate", "lotteries", "build"])
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--max-secs", type=float, default=MAX_SECS)
    ap.add_argument("--min-swap-mb", type=float, default=512)
    ap.add_argument("--min-free-pct", type=float, default=15)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    log = file_logger(f"{OUT}/run.log")
    rec = V21.run_record(argparse.Namespace(tests="", workers=a.workers), a.phase)
    rec["script_sha256"] = __import__("hashlib").sha256(open(__file__, "rb").read()).hexdigest()
    log(f"run record {json.dumps(rec, sort_keys=True)}")
    if rec["code_dirty"]:
        raise SystemExit("engine, agents, analysis or configs has uncommitted changes: commit first")
    {"enumerate": phase_enumerate, "lotteries": phase_lotteries, "build": phase_build}[a.phase](a, log)


if __name__ == "__main__":
    main()
