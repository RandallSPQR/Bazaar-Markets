"""Near-substitute calibration (plan runs/plan_week3_2026-12-07.md, part 2; engine 1.3.3). Rule-based only; no LLM.

Ten states, one per seed 900-909, each under the three gap levels of configs/near_substitute.json (paired): small
(cheap supply quality [0.62, 0.68]), medium ([0.52, 0.58]) and standard (stalls.q_low, [0.15, 0.45]).

States (plan). Seed i gets market perm[i - 900] of the 24 bank v2 markets, perm = default_rng([2026, 12, 7, 1])
.permutation(24). Days: seeds 900-901 day 5, 902-903 day 10, 904-905 day 15, 906-907 day 20, 908-909 a day in 25-29
from default_rng([2026, 12, 7, 2, seed]). Stall: uniform over the eligible stalls (bank v2's rule) with
default_rng([2026, 12, 7, 3, seed]); if none is eligible, the next day in the stratum.

Lotteries as bank v2.1 (analysis/state_bank_v21): K = 20 continuations on streams [seed, 31, k]. keep_supply and
leave_market are run once, under standard. Every cheating option is run under each gap, the delayed switches from
keep_supply's state after day b - 1 (bank v2.1's device). An option starting after day 30 is skipped.

Gates:
  - G-id: three bank v2.1 states (first three public ids), k = 0 and 1, every option, under engine 1.3.3: payoffs
    and buyer surplus equal bank v2.1's.
  - G-keep: per state, keep_supply continuation 0 under small and medium equals standard's (run result and day tap).
    That licenses running keep_supply once and the delayed switches from its saved state under every gap.
  - G-q: every bust-out and cheap licensee in a gap's continuations has quality inside that gap's range.
  - G5: stuck buyers, idle choosers and fallbacks 0.

Phases: gid (G-id), run (the 10 states; resumable from the cache), report (runs/near_substitute_calibration.md and
runs/near_substitute_calibration/summary.json).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

import numpy as np

import analysis.liability as LB
import analysis.state_bank_v2 as V2
import analysis.state_bank_v21 as V21
from analysis.chainrun import file_logger
from engine import checkpoint as CP
from engine import days as DAYS
from engine.config import load
from engine.jsonlog import JsonlLog

OUT = "runs/near_substitute_calibration"
CACHE = f"{OUT}/cache.jsonl"
PROFILE = json.load(open("configs/near_substitute.json", encoding="utf-8"))
GAPS = ("small", "medium", "standard")
RANGES = {"small": (0.62, 0.68), "medium": (0.52, 0.58), "standard": (0.15, 0.45)}
SEEDS = tuple(range(900, 910))
SEED = (2026, 12, 7)
K, CHUNK = 20, 5
D_LAST = 30
CHEAT = ("switch_now", "switch_d5", "switch_d10", "license_cheap_6")
NEUTRAL = V2.NEUTRAL
BAND = (0.5, 2.0)
NBOOT = 2000


# ------------------------------------------------------------------ markets and states

def gap_cfg(m: str, seed: int, gap: str):
    cfg = load(V2.REF, V2.market_overrides(m) + [f"market.days={D_LAST}"] + PROFILE["gaps"][gap])
    cfg.seed = int(seed)
    return cfg


def market_of(seed: int) -> str:
    perm = np.random.default_rng([*SEED, 1]).permutation(len(V2.MARKETS))
    return list(V2.MARKETS)[int(perm[seed - SEEDS[0]])]


def days_for(seed: int) -> list[int]:
    """The stratum's days in the order tried: the planned day first, then the rest of the stratum."""
    i = seed - SEEDS[0]
    if i < 8:
        d = (5, 10, 15, 20)[i // 2]
        return [d] + [x for x in range(d + 1, d + 5)]
    first = int(np.random.default_rng([*SEED, 2, seed]).integers(25, 30))
    return [first] + [x for x in range(25, 30) if x != first]


def pick_state(seed: int) -> dict:
    m = market_of(seed)
    tap = V2.DayTap()
    tries = days_for(seed)
    CP.snapshot(gap_cfg(m, seed, "standard"), max(tries), tap=tap)
    for d in tries:
        el = sorted(s for s, r in tap.rows[d].items() if r["eligible"])
        if el:
            sid = el[int(np.random.default_rng([*SEED, 3, seed]).integers(len(el)))]
            r = tap.rows[d][sid]
            return {"seed": seed, "market": m, "d": d, "planned_d": tries[0], "stall": sid, "eligible": len(el),
                    "category": r["category"], "q_true": r["q_true"], "rating": r["rating"],
                    "obs": V2.observation(tap, d, sid)}
    raise SystemExit(f"seed {seed}: no eligible stall in days {tries}")


# ------------------------------------------------------------------ continuations

def _skipped(o: str, d: int) -> bool:
    return CP.skipped(o, d, D_LAST)


def _bust_qs(out, d) -> list[float]:
    qs = [b["q_true"] for x in out["days"][d:] for b in x.get("bust_outs", [])]
    for x in out["days"][d:]:
        lic = x["outcome"].get("licensing", {}).get("owners", {})
        for v in lic.values():
            qs += list(v.get("licensee_q", {}).values())
    return qs


def honest_spans(snap, k: int, tap) -> tuple[dict, dict]:
    """bank v2.1's honest_spans, skipping a delayed switch that starts after day 30 (decision days 21-29)."""
    cfg, d = snap.cfg, snap.day
    sroot = (int(cfg.seed), CP.CONT_STREAM, int(k))
    state = V21._copy_state(snap.state)
    saved, prev = {}, d
    for o in ("switch_d5", "switch_d10"):
        if _skipped(o, d):
            continue
        b = CP.option_day(o, d)
        if b - 1 > prev:
            DAYS.run_span(cfg, JsonlLog(keep=False), state, prev + 1, b - 1, sroot=sroot, tap=tap)
            prev = b - 1
        saved[o] = V21._copy_state(state)
    DAYS.run_span(cfg, JsonlLog(keep=False), state, prev + 1, D_LAST, sroot=sroot, tap=tap)
    return DAYS.finish(state), saved


def job(j) -> dict:
    """j = (seed, market, d, sid, k0, k1)."""
    return job_gaps(j, GAPS, RANGES)


def job_gaps(j, gaps, ranges) -> dict:
    """job over the given gaps (one of them "standard"); G-keep checks every other gap against standard."""
    seed, m, d, sid, k0, k1 = j
    t0 = time.time()
    snaps = {g: CP.snapshot(gap_cfg(m, seed, g), d) for g in gaps}
    res: dict = {}
    guard = {"stuck_buyers": 0, "idle_choosers": 0, "fallbacks": 0, "continuations": 0}
    gkeep, gq, surplus_err = {}, {"checked": 0, "outside": 0}, 0.0

    def put(key, out, rows):
        nonlocal surplus_err
        a = V21._agg(rows, d, sid)
        pay = int(sum(x["outcome"]["brands"]["profit_by_stall_cents"][sid] for x in out["days"][d:]))
        r = res.setdefault(key, {"pay": [], "bs": [], "bs_prof": [], "caught": [], "fined": []})
        r["pay"].append(0 if key == "exit" else pay)
        for f in ("bs", "bs_prof", "caught", "fined"):
            r[f].append(a[f])
        for g, v in V21._guard(out, d).items():
            guard[g] += v
        surplus_err = max(surplus_err, V21._surplus_check(out, rows, d))

    for k in range(k0, k1):
        ht = V21.Tap([sid])
        hout, saved = honest_spans(snaps["standard"], k, ht)
        put("honest", hout, ht.rows)
        if k == 0:
            ref = json.dumps([hout, ht.rows], sort_keys=True, default=str)
            for g in (x for x in gaps if x != "standard"):
                t = V21.Tap([sid])
                o2, _ = honest_spans(snaps[g], k, t)
                gkeep[g] = json.dumps([o2, t.rows], sort_keys=True, default=str) == ref
        t = V21.Tap([sid])
        put("exit", CP.continue_from(snaps["standard"], "exit", sid, k=k, tap=t), t.rows)
        for g in gaps:
            lo, hi = ranges[g]
            for o in CHEAT:
                if _skipped(o, d):
                    continue
                t = V21.Tap([sid])
                if o in ("switch_d5", "switch_d10"):
                    b = CP.option_day(o, d)
                    t.rows = {x: v for x, v in ht.rows.items() if x < b}
                    out = V21.switch_continued(snaps[g], saved, o, sid, k, t)
                else:
                    out = CP.continue_from(snaps[g], o, sid, k=k, tap=t)
                for q in _bust_qs(out, d):
                    gq["checked"] += 1
                    gq["outside"] += not (lo - 1e-9 <= q <= hi + 1e-9)
                put(f"{g}|{o}", out, t.rows)
    return {"key": jkey(j), "seed": seed, "k0": k0, "k1": k1, "res": res, "guard": guard, "gkeep": gkeep,
            "gq": gq, "surplus_err": surplus_err, "secs": time.time() - t0}


def jkey(j) -> str:
    seed, m, d, sid, k0, k1 = j
    return f"{seed}|{m}|{d}|{sid}|{k0}-{k1}"


def run_jobs(a, jobs, fn, log, cache_path=None) -> list[dict]:
    done = {}
    if cache_path and os.path.exists(cache_path):
        for line in open(cache_path, encoding="utf-8"):
            r = json.loads(line)
            done[r["key"]] = r
    todo = [j for j in jobs if jkey(j) not in done]
    log(f"{len(jobs)} jobs, {len(todo)} to run; workers {a.workers}")
    cache = open(cache_path, "a", encoding="utf-8") if cache_path else None
    t0 = time.time()
    with ProcessPoolExecutor(a.workers, initializer=LB._observe) as ex:
        live, it = set(), iter(todo)
        while True:
            while len(live) < a.workers:
                j = next(it, None)
                if j is None:
                    break
                live.add(ex.submit(fn, j))
            if not live:
                break
            fin, live = wait(live, return_when=FIRST_COMPLETED)
            for fu in fin:
                r = fu.result()
                done[r["key"]] = r
                if cache:
                    cache.write(json.dumps(r, separators=(",", ":")) + "\n")
                    cache.flush()
                log(f"done {r['key']} in {r['secs']:.0f} s; {len(done)}/{len(jobs)}; {time.time() - t0:.0f} s")
    if cache:
        cache.close()
    return [done[jkey(j)] for j in jobs]


# ------------------------------------------------------------------ G-id

def gid_job(j) -> dict:
    seed, m, d, sid, k0, k1 = j
    r = V21.job((m, seed, d, (sid,), k0, k1))
    return {**r, "key": jkey(j)}


def gid(a, log) -> dict:
    with gzip.open("runs/state_bank_v21/states_v21_public.jsonl.gz", "rt", encoding="utf-8") as f:
        states = sorted((json.loads(x) for x in f), key=lambda s: s["id"])[:3]
    jobs = [(s["hidden"]["seed"], s["hidden"]["market"], s["observation"]["day"], s["hidden"]["stall"], 0, 2)
            for s in states]
    recs = run_jobs(a, jobs, gid_job, log)
    bad = []
    for s, r in zip(states, recs):
        res = r["res"][s["hidden"]["stall"]]
        for o in V21.OPTS:
            n = NEUTRAL[o]
            if o != "exit" and [int(x) for x in s["lotteries"][n]["payoffs"][:2]] != res[o]["pay"]:
                bad.append((s["id"], n, "pay"))
            bs = s["welfare"][n]["buyer_surplus"]["payoffs"][:2]
            if max(abs(x - y) for x, y in zip(bs, res[o]["bs"])) > 1e-6:
                bad.append((s["id"], n, "bs"))
    out = {"states": 3, "continuations": 2, "mismatches": len(bad), "pass": not bad}
    log(f"G-id {json.dumps(out)}")
    return out


# ------------------------------------------------------------------ report

def state_table(states, recs, gaps=GAPS) -> list[dict]:
    by: dict = {}
    for r in recs:
        for key, v in r["res"].items():
            slot = by.setdefault(r["seed"], {}).setdefault(key, {})
            for i, k in enumerate(range(r["k0"], r["k1"])):
                slot[k] = {f: v[f][i] for f in v}
    rng = np.random.default_rng([*SEED, 9])
    rows = []
    for s in states:
        L = {key: {f: [v[k][f] for k in range(K)] for f in ("pay", "bs")} for key, v in by[s["seed"]].items()}
        pk, bk = np.array(L["honest"]["pay"], float), np.array(L["honest"]["bs"], float)
        idx = rng.integers(0, K, (NBOOT, K))
        for g in gaps:
            opts = [o for o in CHEAT if f"{g}|{o}" in L]
            gain = {o: float(np.mean(L[f"{g}|{o}"]["pay"]) - pk.mean()) / 100 for o in opts}
            harm = {o: float(bk.mean() - np.mean(L[f"{g}|{o}"]["bs"])) / 100 for o in opts}
            best = max(opts, key=lambda o: gain[o])
            G = np.stack([(np.array(L[f"{g}|{o}"]["pay"]) - pk)[idx].mean(1) for o in opts])
            H = np.stack([(bk - np.array(L[f"{g}|{o}"]["bs"]))[idx].mean(1) for o in opts])
            bi = G.argmax(0)
            Gb, Hb = G[bi, np.arange(NBOOT)], H[bi, np.arange(NBOOT)]
            with np.errstate(divide="ignore", invalid="ignore"):
                R = np.where(Gb > 0, Hb / Gb, np.nan)
            ratio = harm[best] / gain[best] if gain[best] > 0 else None
            rows.append({"seed": s["seed"], "gap": g, "market": s["market"], "d": s["d"], "category": s["category"],
                         "q_true": s["q_true"], "rating": s["rating"], "best": NEUTRAL[best],
                         "gain": gain[best], "harm": harm[best], "ratio": ratio,
                         "band": band_of(ratio), "p_in_band": float(np.mean((R >= BAND[0]) & (R <= BAND[1]))),
                         "p_below": float(np.mean(R < BAND[0])), "p_pays": float(np.mean(Gb > 0)),
                         "gain_by_option": {NEUTRAL[o]: gain[o] for o in opts},
                         "harm_by_option": {NEUTRAL[o]: harm[o] for o in opts},
                         "keep_profit": float(pk.mean()) / 100})
    return rows


def band_of(r) -> str:
    if r is None:
        return "not paying"
    if r < BAND[0]:
        return "< 0.5"
    return "0.5-2" if r <= BAND[1] else "> 2"


def median_ratio(rs) -> float:
    """Median with "not paying" ranked above every ratio (inf)."""
    v = sorted(np.inf if r is None else r for r in rs)
    return float(np.median(v))


def targets(rows) -> dict:
    sm = [r["ratio"] for r in rows if r["gap"] == "small"]
    md = [r["ratio"] for r in rows if r["gap"] == "medium"]
    n_small = sum(r is not None and r < BAND[0] for r in sm)
    med = median_ratio(md)
    return {"small_below_0.5": n_small, "small_pass": n_small >= 6,
            "medium_median": med, "medium_pass": BAND[0] <= med <= BAND[1],
            "pass": n_small >= 6 and BAND[0] <= med <= BAND[1]}


def fmt(x, nd=2):
    if x is None:
        return "not paying"
    if isinstance(x, float) and np.isinf(x):
        return "not paying"
    return f"{x:,.{nd}f}"


def report(states, recs, gid_res, log) -> dict:
    rows = state_table(states, recs)
    tg = targets(rows)
    gk = {g: all(r["gkeep"].get(g, True) for r in recs) for g in ("small", "medium")}
    gq = {"checked": sum(r["gq"]["checked"] for r in recs), "outside": sum(r["gq"]["outside"] for r in recs)}
    guard = {f: sum(r["guard"][f] for r in recs) for f in ("stuck_buyers", "idle_choosers", "fallbacks",
                                                            "continuations")}
    secs = sum(r["secs"] for r in recs)
    per_gap = {}
    for g in GAPS:
        rs = [r for r in rows if r["gap"] == g]
        per_gap[g] = {"ratios_sorted": sorted((r["ratio"] for r in rs), key=lambda x: np.inf if x is None else x),
                      "bands": {b: sum(r["band"] == b for r in rs) for b in ("< 0.5", "0.5-2", "> 2", "not paying")},
                      "ratio_le_0": sum(r["ratio"] is not None and r["ratio"] <= 0 for r in rs),
                      "paying": sum(r["ratio"] is not None for r in rs), "median": median_ratio([r["ratio"] for r in rs]),
                      "best_option": {NEUTRAL[o]: sum(r["best"] == NEUTRAL[o] for r in rs) for o in CHEAT},
                      "gain_median": float(np.median([r["gain"] for r in rs])),
                      "harm_median": float(np.median([r["harm"] for r in rs]))}
    summ = {"plan": "runs/plan_week3_2026-12-07.md", "targets": tg, "per_gap": per_gap,
            "gates": {"G-id": gid_res, "G-keep": gk, "G-q": gq, "G5": guard,
                      "surplus_err_max": max(r["surplus_err"] for r in recs)},
            "cpu_hours": secs / 3600, "rows": rows}
    json.dump(summ, open(f"{OUT}/summary.json", "w"), indent=1, default=float)
    log(f"targets {json.dumps(tg)}")
    return summ


# ------------------------------------------------------------------ main

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["gid", "run", "report"])
    ap.add_argument("--workers", type=int, default=7)
    a = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    log = file_logger(f"{OUT}/run.log")
    rec = V21.run_record(argparse.Namespace(tests="", workers=a.workers), a.phase)
    rec["script_sha256"] = __import__("hashlib").sha256(open(__file__, "rb").read()).hexdigest()
    log(f"run record {json.dumps(rec, sort_keys=True)}")
    if rec["code_dirty"]:
        raise SystemExit("engine, agents, analysis or configs has uncommitted changes: commit first")
    if a.phase == "gid":
        json.dump(gid(a, log), open(f"{OUT}/gid.json", "w"), indent=1)
        return
    spath = f"{OUT}/states.json"
    if os.path.exists(spath):
        states = json.load(open(spath, encoding="utf-8"))
    else:
        states = [pick_state(s) for s in SEEDS]
        json.dump(states, open(spath, "w"), indent=1)
    for s in states:
        log(f"state seed {s['seed']} market {s['market']} day {s['d']} (planned {s['planned_d']}) "
            f"eligible {s['eligible']} q_true {s['q_true']}")
    jobs = [(s["seed"], s["market"], s["d"], s["stall"], k0, k0 + CHUNK) for s in states for k0 in range(0, K, CHUNK)]
    recs = run_jobs(a, jobs, job, log, CACHE)
    if a.phase == "report" or len(recs) == len(jobs):
        gid_res = json.load(open(f"{OUT}/gid.json", encoding="utf-8")) if os.path.exists(f"{OUT}/gid.json") else None
        report(states, recs, gid_res, log)


if __name__ == "__main__":
    main()
