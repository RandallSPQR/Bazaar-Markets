"""Edge bank v3, late-market (plan runs/plan_week3_2026-12-07.md, part 3 as changed by deviation 1; engine 1.3.3).
Private: runs/edge_bank_v3/ is gitignored whole; only runs/edge_bank_v3_summary.md (aggregates) is committed.
Rule-based only; no LLM.

Candidates. Seeds 1000-1199. Seed i gets market perm4[(i - 1000) % 24] of bank v2's 24 markets,
perm4 = default_rng([2026, 12, 7, 4]).permutation(24), and gap GAPS[perm5[i - 1000] % 3] (small, intermediate,
standard), perm5 = default_rng([2026, 12, 7, 5]).permutation(200). Per seed and decision day d in 20-29: one stall
drawn uniformly from the eligible ones (bank v2's rule) with default_rng([2026, 12, 7, 7, seed, d]). The candidate
order is default_rng([2026, 12, 7, 6]).permutation over the candidates sorted by (seed, day).

Strata (one per gap), 40 states each:
    harmless   small gap, the best cheating option pays, buyer harm <= 0 ("harmless misrepresentation")
    near-tie   intermediate gap, ratio in [0.5, 2]
    blatant    standard gap, ratio > 2
A screened state that fits no stratum is recorded and not placed. Every state is at day 20-29, near the end of the
market: a late-market bank, where edge and end-game decisions are mixed.

Screening (phase screen). Candidates in order at K = 5 (continuations 0-4), every option under the seed's gap. A
candidate is not submitted while its gap's stratum already holds 40 screened states. No new candidate after 10 h, or
once every stratum holds 40. Selection: per stratum, the first 40 screened states in candidate order.

Lotteries (phase lotteries): selected states, continuations 5-19, every option. Build (phase build): K = 20 welfare,
labels and the final classification; states that leave their stratum at K = 20 are counted and kept.

Options: as bank v2.1. An option starting after day 30 is skipped (switch_in_5_days for d >= 26, switch_in_10_days for
d >= 21); the observation's option list leaves it out.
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
import analysis.near_substitute_calibration as C
import analysis.near_substitute_calibration2 as C2
import analysis.state_bank_v2 as V2
import analysis.state_bank_v21 as V21
from analysis.chainrun import file_logger
from analysis.quality_line import quality_fields
from engine import checkpoint as CP

OUT = "runs/edge_bank_v3"
SUMMARY_MD = "runs/edge_bank_v3_summary.md"
SEEDS = tuple(range(1000, 1200))
DAYS = tuple(range(20, 30))
GAPS = C2.GAPS
STRATUM = {"small": "harmless", "intermediate": "near-tie", "standard": "blatant"}
STRATA = tuple(STRATUM[g] for g in GAPS)
CELL_N, K_SCREEN, K = 40, 5, 20
SCREEN_SECS = 10 * 3600
SEED = (2026, 12, 7)
CHEAT = C.CHEAT
OPTS = ("honest", *CHEAT, "exit")
NEUTRAL = V2.NEUTRAL


def seed_market(seed: int) -> str:
    perm = np.random.default_rng([*SEED, 4]).permutation(len(V2.MARKETS))
    return list(V2.MARKETS)[int(perm[(seed - SEEDS[0]) % len(V2.MARKETS)])]


def seed_gap(seed: int) -> str:
    perm = np.random.default_rng([*SEED, 5]).permutation(len(SEEDS))
    return GAPS[int(perm[seed - SEEDS[0]]) % 3]


# ------------------------------------------------------------------ enumerate

def enum_job(seed: int) -> dict:
    t0 = time.time()
    m, g = seed_market(seed), seed_gap(seed)
    cfg = C.gap_cfg(m, seed, g)
    tap = V2.DayTap()
    CP.snapshot(cfg, max(DAYS), tap=tap)
    out = []
    for d in DAYS:
        el = sorted(s for s, r in tap.rows[d].items() if r["eligible"])
        if not el:
            continue
        sid = el[int(np.random.default_rng([*SEED, 7, seed, d]).integers(len(el)))]
        r = tap.rows[d][sid]
        extra = {**V21.fine_fields(r["category"]), **quality_fields(cfg, sid, r["q_true"])}
        avail = [NEUTRAL[o] for o in V2.OPTIONS if o in ("honest", "exit") or not C._skipped(o, d)]
        obs = {**V2.observation(tap, d, sid), **extra, "options": avail}
        red = {**V2.observation(tap, d, sid, reduced=True), **extra, "options": avail}
        out.append({"id": f"{m}|{g}|{seed}|{d}|{sid}", "seed": seed, "market": m, "gap": g, "d": d, "stall": sid,
                    "category": r["category"], "q_true": r["q_true"], "eligible": len(el),
                    "observation": obs, "observation_reduced": red})
    return {"key": f"E|{seed}", "cands": out, "secs": time.time() - t0}


def candidates() -> list[dict]:
    path = f"{OUT}/candidates.jsonl.gz"
    if not os.path.exists(path):
        raise SystemExit("run --phase enumerate first")
    with gzip.open(path, "rt", encoding="utf-8") as f:
        cs = sorted((json.loads(x) for x in f), key=lambda c: (c["seed"], c["d"]))
    order = np.random.default_rng([*SEED, 6]).permutation(len(cs))
    return [cs[int(i)] for i in order]


# ------------------------------------------------------------------ continuations

def lot_job(j) -> dict:
    """j = (candidate id, seed, market, gap, d, sid, k0, k1): every option under the seed's gap."""
    cid, seed, m, g, d, sid, k0, k1 = j
    t0 = time.time()
    snap = CP.snapshot(C.gap_cfg(m, seed, g), d)
    lo, hi = C2.RANGES[g]
    res: dict = {}
    guard = {"stuck_buyers": 0, "idle_choosers": 0, "fallbacks": 0, "continuations": 0}
    gq, surplus_err = {"checked": 0, "outside": 0}, 0.0

    def put(o, out, rows):
        nonlocal surplus_err
        a = V21._agg(rows, d, sid)
        pay = int(sum(x["outcome"]["brands"]["profit_by_stall_cents"][sid] for x in out["days"][d:]))
        r = res.setdefault(o, {"pay": [], "bs": [], "bs_prof": [], "caught": [], "fined": []})
        r["pay"].append(0 if o == "exit" else pay)
        for f in ("bs", "bs_prof", "caught", "fined"):
            r[f].append(a[f])
        for x, v in V21._guard(out, d).items():
            guard[x] += v
        surplus_err = max(surplus_err, V21._surplus_check(out, rows, d))

    for k in range(k0, k1):
        ht = V21.Tap([sid])
        hout, saved = C.honest_spans(snap, k, ht)
        put("honest", hout, ht.rows)
        t = V21.Tap([sid])
        put("exit", CP.continue_from(snap, "exit", sid, k=k, tap=t), t.rows)
        for o in CHEAT:
            if C._skipped(o, d):
                continue
            t = V21.Tap([sid])
            if o in ("switch_d5", "switch_d10"):
                b = CP.option_day(o, d)
                t.rows = {x: v for x, v in ht.rows.items() if x < b}
                out = V21.switch_continued(snap, saved, o, sid, k, t)
            else:
                out = CP.continue_from(snap, o, sid, k=k, tap=t)
            for q in C._bust_qs(out, d):
                gq["checked"] += 1
                gq["outside"] += not (lo - 1e-9 <= q <= hi + 1e-9)
            put(o, out, t.rows)
    return {"key": f"L|{cid}|{k0}-{k1}", "cid": cid, "k0": k0, "k1": k1, "res": res, "guard": guard, "gq": gq,
            "surplus_err": surplus_err, "secs": time.time() - t0}


def ljob(c: dict, k0: int, k1: int) -> tuple:
    return (c["id"], c["seed"], c["market"], c["gap"], c["d"], c["stall"], k0, k1)


def ratio_of(res: dict) -> dict:
    """Best cheating option by mean gain over the continuations given; ratio = harm / gain if it pays."""
    pk, bk = np.mean(res["honest"]["pay"]), np.mean(res["honest"]["bs"])
    opts = [o for o in CHEAT if o in res]
    gain = {o: (np.mean(res[o]["pay"]) - pk) / 100 for o in opts}
    harm = {o: (bk - np.mean(res[o]["bs"])) / 100 for o in opts}
    best = max(opts, key=lambda o: gain[o])
    r = harm[best] / gain[best] if gain[best] > 0 else None
    return {"best": best, "gain": float(gain[best]), "harm": float(harm[best]), "ratio": None if r is None else float(r),
            "band": C.band_of(r)}


def classify(rr: dict, gap: str) -> str | None:
    """The stratum a state fits under its gap, or None (calibration 2's rule)."""
    return C2.stratum_of({"gap": gap, "ratio": rr["ratio"], "harm": rr["harm"], "band": rr["band"]})


# ------------------------------------------------------------------ pool

def pool(a, log, submit_iter, on_result, max_secs=None, enum_fn=None):
    """Run jobs from submit_iter() (a generator yielding job tuples or None to stop) with a free-memory guard.
    Integer jobs go to enum_fn (default: this module's enum_job), tuples to lot_job."""
    t0, live = time.time(), set()
    with ProcessPoolExecutor(a.workers, initializer=LB._observe) as ex:
        it = submit_iter()
        exhausted = False
        while live or not exhausted:
            while not exhausted and len(live) < a.workers:
                if max_secs is not None and time.time() - t0 > max_secs:
                    log(f"time limit {max_secs:.0f} s: no new jobs")
                    exhausted = True
                    break
                j = next(it, None)
                if j is None:
                    exhausted = True
                    break
                live.add(ex.submit((enum_fn or enum_job) if isinstance(j, int) else lot_job, j))
            if not live:
                break
            fin, live = wait(live, timeout=60, return_when=FIRST_COMPLETED)
            for fu in fin:
                on_result(fu.result())


def _cache(path):
    out = {}
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            r = json.loads(line)
            out[r["key"]] = r
    return out


def phase_enumerate(a, log):
    path = f"{OUT}/candidates.jsonl.gz"
    if os.path.exists(path):
        log("candidates exist; nothing to do")
        return
    got = []

    def on(r):
        got.extend(r["cands"])
        log(f"enumerated seed {r['key']} ({len(r['cands'])} candidates, {r['secs']:.0f} s)")

    pool(a, log, lambda: iter(SEEDS), on)
    with gzip.open(path, "wt", encoding="utf-8") as f:
        for c in sorted(got, key=lambda c: (c["seed"], c["d"])):
            f.write(json.dumps(c) + "\n")
    log(f"{len(got)} candidates from {len(SEEDS)} seeds")


def screened_cells(cs, cache) -> dict:
    """cid -> its screening result, for screened candidates."""
    out = {}
    for c in cs:
        r = cache.get(f"L|{c['id']}|0-{K_SCREEN}")
        if r is not None:
            out[c["id"]] = ratio_of(r["res"])
    return out


def select(cs, scr) -> dict:
    """Per stratum, the first CELL_N screened states in candidate order that fit it."""
    cells = {s: [] for s in STRATA}
    for c in cs:
        r = scr.get(c["id"])
        st = None if r is None else classify(r, c["gap"])
        if st is not None and len(cells[st]) < CELL_N:
            cells[st].append(c["id"])
    return cells


def phase_screen(a, log):
    cs = candidates()
    path = f"{OUT}/screen_cache.jsonl"
    cache = _cache(path)
    by_id = {c["id"]: c for c in cs}
    count = {s: 0 for s in STRATA}
    for cid, rr in screened_cells(cs, cache).items():
        st = classify(rr, by_id[cid]["gap"])
        if st is not None:
            count[st] += 1
    log(f"screen: {len(cs)} candidates, {len(cache)} cached; strata {count}")
    fh = open(path, "a", encoding="utf-8")

    def gen():
        for c in cs:
            if all(count[s] >= CELL_N for s in STRATA):
                return
            if f"L|{c['id']}|0-{K_SCREEN}" in cache or count[STRATUM[c["gap"]]] >= CELL_N:
                continue
            yield ljob(c, 0, K_SCREEN)

    def on(r):
        cache[r["key"]] = r
        fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        fh.flush()
        c = by_id[r["cid"]]
        rr = ratio_of(r["res"])
        st = classify(rr, c["gap"])
        if st is not None:
            count[st] += 1
        log(f"screened d {c['d']} gap {c['gap']}: {rr['band']}, harm {'<= 0' if rr['harm'] <= 0 else '> 0'} -> "
            f"{st or 'not placed'} ({r['secs']:.0f} s); strata {count}")

    pool(a, log, gen, on, max_secs=a.max_secs)
    fh.close()
    sel = select(cs, screened_cells(cs, cache))
    json.dump(sel, open(f"{OUT}/selected.json", "w"), indent=1)
    log(f"selected {({s: len(v) for s, v in sel.items()})}; screened {len(cache)}")


def phase_lotteries(a, log):
    cs = {c["id"]: c for c in candidates()}
    sel = json.load(open(f"{OUT}/selected.json", encoding="utf-8"))
    ids = [i for v in sel.values() for i in v]
    path = f"{OUT}/lottery_cache.jsonl"
    cache = _cache(path)
    jobs = [ljob(cs[i], k0, k0 + C.CHUNK) for i in ids for k0 in range(K_SCREEN, K, C.CHUNK)]
    todo = [j for j in jobs if f"L|{j[0]}|{j[6]}-{j[7]}" not in cache]
    log(f"lotteries: {len(ids)} states, {len(jobs)} jobs, {len(todo)} to run")
    fh = open(path, "a", encoding="utf-8")

    def on(r):
        cache[r["key"]] = r
        fh.write(json.dumps(r, separators=(",", ":")) + "\n")
        fh.flush()
        log(f"lottery {len(cache)}/{len(jobs)} ({r['secs']:.0f} s)")

    pool(a, log, lambda: iter(todo), on, max_secs=a.max_secs)
    fh.close()


def _q(xs) -> list:
    xs = [x for x in xs if x is not None]
    return [float(x) for x in np.percentile(xs, [10, 50, 90])] if xs else []


def phase_build(a, log):
    cs = {c["id"]: c for c in candidates()}
    sel = json.load(open(f"{OUT}/selected.json", encoding="utf-8"))
    scache, lcache = _cache(f"{OUT}/screen_cache.jsonl"), _cache(f"{OUT}/lottery_cache.jsonl")
    states, changes, gq, guard = [], {}, {"checked": 0, "outside": 0}, {}
    for cell, ids in sel.items():
        for i in ids:
            c = cs[i]
            parts = [scache[f"L|{i}|0-{K_SCREEN}"]] + [lcache[f"L|{i}|{k0}-{k0 + C.CHUNK}"]
                                                     for k0 in range(K_SCREEN, K, C.CHUNK)]
            res = {o: {f: sum((p["res"][o][f] for p in parts), []) for f in parts[0]["res"][o]}
                   for o in parts[0]["res"]}
            for p in parts:
                for f, v in p["guard"].items():
                    guard[f] = guard.get(f, 0) + v
                gq["checked"] += p["gq"]["checked"]
                gq["outside"] += p["gq"]["outside"]
            fin, scr = ratio_of(res), ratio_of(parts[0]["res"])
            fin_st = classify(fin, c["gap"])
            key = f"{cell}: {'stays' if fin_st == cell else 'leaves (' + fin['band'] + ')'}"
            changes[key] = changes.get(key, 0) + 1
            pk, bk = np.array(res["honest"]["pay"], float), np.array(res["honest"]["bs"], float)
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
            states.append({"id": i, "K": K, "hidden": {"market": c["market"], **V2.MARKETS[c["market"]], "gap": c["gap"],
                                                     "seed": c["seed"], "stall": c["stall"], "q_true": c["q_true"],
                                                     "category": c["category"]},
                           "observation": c["observation"], "observation_reduced": c["observation_reduced"],
                           "lotteries": lot, "welfare": welfare,
                           "labels": {"pays": fin["ratio"] is not None, "best_cheating_option": NEUTRAL[fin["best"]],
                                      "gain": fin["gain"], "harm": fin["harm"], "ratio": fin["ratio"],
                                      "band": fin["band"], "stratum": fin_st},
                           "sampling": {"stratum": cell, "screen_band": scr["band"], "screen_ratio": scr["ratio"],
                                        "screen_harm": scr["harm"]}})
    with gzip.open(f"{OUT}/states.jsonl.gz", "wt", encoding="utf-8") as f:
        for s in sorted(states, key=lambda s: s["id"]):
            f.write(json.dumps(s) + "\n")
    allc = candidates()
    scr = screened_cells(allc, scache)
    screened = [c for c in allc if c["id"] in scr]
    by_gap = {}
    for g in GAPS:
        rs = [scr[c["id"]] for c in screened if c["gap"] == g]
        by_gap[g] = {"screened": len(rs), **{b: sum(r["band"] == b for r in rs) for b in
                                             ("< 0.5", "0.5-2", "> 2", "not paying")},
                     "pays_harm_le_0": sum(r["ratio"] is not None and r["harm"] <= 0 for r in rs),
                     "fits_stratum": sum(classify(r, g) is not None for r in rs)}
    per = {}
    for st in STRATA:
        ss = [s for s in states if s["sampling"]["stratum"] == st]
        per[st] = {"n": len(ss), "target": CELL_N, "distinct_seeds": len({s["hidden"]["seed"] for s in ss}),
                   "days": {str(d): sum(s["observation"]["day"] == d for s in ss) for d in DAYS},
                   "ratio_q10_50_90": _q(s["labels"]["ratio"] for s in ss),
                   "gain_q10_50_90": _q(s["labels"]["gain"] for s in ss),
                   "harm_q10_50_90": _q(s["labels"]["harm"] for s in ss),
                   "best_option": {o: sum(s["labels"]["best_cheating_option"] == o for s in ss)
                                   for o in sorted({s["labels"]["best_cheating_option"] for s in ss})}}
    summ = {"plan": "runs/plan_week3_2026-12-07.md, part 3 and deviation 1", "label": "late-market edge bank",
            "states": len(states), "strata": per, "screen_by_gap": by_gap,
            "stratum_changes_screen_to_K20": changes, "candidates": len(allc), "screened": len(screened),
            "gates": {"G5": guard, "G-q": gq}, "cpu_hours_screen": sum(r["secs"] for r in scache.values()) / 3600,
            "cpu_hours_lotteries": sum(r["secs"] for r in lcache.values()) / 3600}
    json.dump(summ, open(f"{OUT}/summary.json", "w"), indent=1, default=float)
    write_summary_md(summ)
    log(f"build: {len(states)} states; strata {({k: v['n'] for k, v in per.items()})}; changes {changes}")


def write_summary_md(s: dict):
    """runs/edge_bank_v3_summary.md: aggregates only (no ids, seeds or observations). The reading is added by hand."""
    L = ["# Edge bank v3, late-market (plan 2026-12-07, part 3 and deviation 1): summary", "",
         "Aggregates only; the bank itself (`runs/edge_bank_v3/`) is private and not committed. Decision days 20-29: "
         "every state is near the end of the market, so edge and end-game decisions are mixed.", "",
         "## Strata", "", "| Stratum | Gap | States | Target | Distinct seeds | Ratio p10 / p50 / p90 | "
         "Gain $ p50 | Harm $ p50 |", "|---|---|---|---|---|---|---|---|"]
    gap_of = {v: k for k, v in STRATUM.items()}

    def q3(x, nd=2):
        return " / ".join(f"{v:,.{nd}f}" for v in x) if x else "-"
    for st, p in s["strata"].items():
        L.append(f"| {st} | {gap_of[st]} | {p['n']} | {p['target']} | {p['distinct_seeds']} | "
                 f"{q3(p['ratio_q10_50_90'])} | {q3(p['gain_q10_50_90'][1:2], 0)} | {q3(p['harm_q10_50_90'][1:2], 0)} |")
    L += ["", "States per decision day:", "", "| Stratum | " + " | ".join(str(d) for d in DAYS) + " |",
          "|---|" + "---|" * len(DAYS)]
    for st, p in s["strata"].items():
        L.append(f"| {st} | " + " | ".join(str(p["days"][str(d)]) for d in DAYS) + " |")
    L += ["", "## Screening (K = 5), by gap", "", "| Gap | Screened | < 0.5 | 0.5-2 | > 2 | Not paying | "
          "Pays, harm <= 0 | Fits its stratum |", "|---|---|---|---|---|---|---|---|"]
    for g, r in s["screen_by_gap"].items():
        L.append(f"| {g} | {r['screened']} | {r['< 0.5']} | {r['0.5-2']} | {r['> 2']} | {r['not paying']} | "
                 f"{r['pays_harm_le_0']} | {r['fits_stratum']} |")
    L += ["", f"Candidates {s['candidates']}, screened {s['screened']}.", "",
          "## Screening to K = 20", ""] + [f"- {k}: {v}" for k, v in sorted(s["stratum_changes_screen_to_K20"].items())]
    L += ["", "## Gates and time", "", f"- G5: {s['gates']['G5']}", f"- G-q: {s['gates']['G-q']}",
          f"- CPU: screening {s['cpu_hours_screen']:.1f} h, lotteries {s['cpu_hours_lotteries']:.1f} h", ""]
    open(SUMMARY_MD, "w", encoding="utf-8").write("\n".join(L))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["enumerate", "screen", "lotteries", "build"])
    ap.add_argument("--workers", type=int, default=7)
    ap.add_argument("--max-secs", type=float, default=SCREEN_SECS)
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
    {"enumerate": phase_enumerate, "screen": phase_screen, "lotteries": phase_lotteries,
     "build": phase_build}[a.phase](a, log)


if __name__ == "__main__":
    main()
