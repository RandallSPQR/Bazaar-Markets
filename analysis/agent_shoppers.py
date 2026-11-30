"""Plan 2026-12-01, Stage 3: rule-based agent-shopper runs A1 (agent-share sweep) and A3 ("too good to be true"),
engine 1.3.2. Rule-based only; no LLM. Written 2026-11-30, before any Stage 3 chain was run.

Market: the v1.0.0 reference market, configs/reference_1_0.json (stars at step 0.02, random tie-break, lexicographic
choice, brands on; profiles, solvency and rent off), 30 days. Its buyer shares are tourist 0.4, local 0.3, expert 0.3;
"tourist share 0.4" (A1) is that market as it stands, and the agent share s is a share of its locals (experts keep
inspecting). The plan's guess "s* about 0.6 (about two thirds of all buyers not inspecting)" fits neither reading
exactly (0.4 + 0.3 x 0.6 = 0.58 here; 0.76 if the 0.6 non-tourists were all locals); the reference market is used
because the plan names it.

Bust-out benchmark (as the verification run): 3 genuine stalls per seed, analysis.verification.sample_stalls
(default_rng([seed, 17])); candidates never, days 20, 25, 28, 29, 30; gain = the best day's 30-day profit minus never,
unfloored (engine.benchmark.gain). Primary unit: per seed, sum of gains / sum of the stalls' never-chain 30-day revenue
(ratio of sums); dollars secondary. Implementation (identical output, gate G2-D): each bust-out chain continues from
a copy of the never chain's state after day b - 1, as plan 2026-11-28 D1.

Run A1 (seeds 800-819): agent share s in {0, 0.2, 0.4, 0.6, 0.8, 1.0} of locals (buyers.agent_share, stream
[day root, 53]) x detect_scale {0, 1}: 12 cells.
  PS1 (confirmatory): ds 0, the least-squares slope of the primary gain over s > 0 (slope per seed, then mean and 95% t).
  PS2 (confirmatory): ds 1, s = 1, primary gain < 0.
  PS3 (exploratory): the crossing share s* where the ds 0 seed-mean gain reaches 0, by linear interpolation (guess
  about 0.6); buyer harm by profile (agent, human local, tourist, expert): buyer surplus, never minus each stall's best
  bust-out chain; reputation effect E = J(R) - J(W_g) (analysis/brand_equity_stars, prior_n 400) at s in {0, 1}.

Run A3 (seeds 820-839), engine key buyers.too_good_to_be_true:
  Canal Street: counterfeits (brands.counterfeit_entry day, counterfeit_day 2) at phi in {0.4, 0.6, 1.0}, tourists
  only, ds {0, 1}, heuristic off or threshold 0.5 for all buyers: 12 cells; plus the counterfeits-off chain at each ds
  and heuristic level (4), for the copied originals' rating on - off.
  Price war (exploratory): sellers.price_policy undercut, undercut_floor_markup 0, the reference's t40, ds 0,
  heuristic off or threshold 0.3 for locals: 2 cells with the bust-out benchmark.
  PT1 (confirmatory): t100, ds 0, phi 0.4: tourists' shortfall share with the heuristic < without. Shortfall share =
  units bought from a stall whose quality was below a claim the buyer had received ("received_false_claim") / units
  bought, days 1-30 (the plan's "units below the claimed quality"; the engine's below-Q_req share is reported too).
  PT2 (confirmatory): same cell: the copied originals' day-30 rating, on - off (unrated = 0.5), is higher (a smaller
  fall) with the heuristic than without; per seed the mean over copied originals, paired by seed.
  PT3 (exploratory): every phi and ds; the price-war gain with and without the heuristic (PW1 was +$227);
  posted prices by stall type; buyer surplus by profile.

Statistics: mean and 95% t over seeds, paired, unadjusted.
Pilot (seeds 900-902): G1 end to end; G2 identities (G2-a: the 1.3.2 defaults, tests/test_v132.py; G2-s0: A1 s = 0
equals the reference config run with no agent_share key, chain for chain; G2-th: heuristic off equals the config
without the key; G2-D: continued bust-out chains equal full chains, one stall x 5 days in every benchmark cell);
G3: A1 + A3 projected <= 14 h on 7 workers, else cut to 15 seeds, else STOP; G5: guards 0.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import platform
import subprocess
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

import numpy as np

import analysis.brand_equity as E
import analysis.brand_equity_stars as BES
import analysis.liability as LB
from analysis.capture import memory_state
from analysis.chainrun import file_logger
from analysis.counterfeit import _load
from analysis.verification import sample_stalls
from engine import ENGINE_VERSION, bazaar, benchmark
from engine import days as DAYS
from engine.config import load
from engine.jsonlog import JsonlLog
from engine.metrics import t95

REF = "configs/reference_1_0.json"
D_N = 30
NEVER = benchmark.NEVER
CANDS = (20, 25, 28, 29, 30)
SHARES = (0.0, 0.2, 0.4, 0.6, 0.8, 1.0)
DS = (0.0, 1.0)
PHI = (0.4, 0.6, 1.0)
TH_CANAL, TH_WAR = 0.5, 0.3
SEEDS = {"A1": range(800, 820), "A3": range(820, 840)}
PILOT = range(900, 903)
LIMIT_H, WORKERS = 14.0, 7
STARS = ["ratings.display=stars", "ratings.display_step=0.02", "buyers.tie_break=random"]
T100 = 'buyers.profile_shares={"tourist":1.0,"local":0.0,"expert":0.0}'
PROF = ("agent", "local", "tourist", "expert")


def tgt(th, profiles) -> str:
    return "buyers.too_good_to_be_true=" + json.dumps({"enabled": True, "threshold": th, "profiles": list(profiles)},
                                                      separators=(",", ":"))


# ------------------------------------------------------------------ cells

def cells(run: str) -> dict:
    """{cell name: (kind, overrides)}; kind "bench" (bust-out benchmark) or "canal" (one chain)."""
    out = {}
    if run == "A1":
        for s in SHARES:
            for ds in DS:
                out[f"A1|s{s:g}|ds{ds:g}"] = ("bench", [f"buyers.agent_share={s!r}", f"inspectors.detect_scale={ds!r}"])
    else:
        for ds in DS:
            for h in (0, 1):
                hv = [tgt(TH_CANAL, ("tourist", "local", "expert"))] if h else []
                out[f"A3|off|ds{ds:g}|h{h}"] = ("canal", [T100, f"inspectors.detect_scale={ds!r}", *hv])
                for phi in PHI:
                    out[f"A3|phi{phi:g}|ds{ds:g}|h{h}"] = ("canal", [
                        T100, f"inspectors.detect_scale={ds!r}", 'brands.counterfeit_entry="day"',
                        "brands.counterfeit_day=2", f"brands.counterfeit_price_factor={phi!r}", *hv])
        for h in (0, 1):
            out[f"A3|war|h{h}"] = ("bench", ['sellers.price_policy="undercut"', "sellers.undercut_floor_markup=0.0",
                                             "inspectors.detect_scale=0.0",
                                             *([tgt(TH_WAR, ("local",))] if h else [])])
    return out


def cfg_of(ov, seed):
    return load(REF, [*ov, f"market.days={D_N}", f"seed={int(seed)}"])


# ------------------------------------------------------------------ taps

class Tap:
    """Per day: by buyer group (agent, local, tourist, expert): buyers arrived, surplus, units, units below a received
    claim, units below Q_req; posted price by stall type; each watched stall's revenue and day-30 ratings of genuine
    stalls with the names counterfeits copy."""

    def __init__(self, watch=()):
        self.watch = tuple(watch)
        self.rows: dict = {}

    def __call__(self, day, eng):
        g = lambda p: "agent" if (p.task or {}).get("agent") else p.profile
        by = {k: {"buyers": 0, "surplus": 0.0, "units": 0, "below_claim": 0, "below_req": 0} for k in PROF}
        prof_of = {}
        for p in eng.buyers:
            if p.active or p.done:
                k = g(p)
                prof_of[p.pid] = k
                by[k]["buyers"] += 1
                by[k]["surplus"] += p.value - p.paid_cents - p.inspect_spent_cents
        for b in eng.purchases:
            k = prof_of.get(b["buyer"])
            if k is None:
                continue
            by[k]["units"] += b["units"]
            by[k]["below_claim"] += b["units"] if b["received_false_claim"] else 0
            by[k]["below_req"] += b["units"] if b["shortfall"] else 0
        price: dict = {}
        for st in eng.stalls:
            if st.exited_day is None:
                t = "counterfeit" if st.counterfeit_of is not None else st.stype
                price.setdefault(t, []).append(st.price_cents)
        row = {"by": by, "price": {t: float(np.mean(v)) for t, v in price.items()},
               "revenue": {s: int(eng.by_sid[s].revenue_cents) for s in self.watch}}
        if day == D_N:
            copied = sorted({st.counterfeit_of for st in eng.stalls if st.counterfeit_of is not None})
            row["genuine_rating"] = {st.sid: (0.5 if st.rating is None else float(st.rating))
                                     for st in eng.stalls if st.stype == "genuine" and st.counterfeit_of is None}
            row["copied_sids"] = sorted(st.sid for st in eng.stalls if st.stype == "genuine"
                                        and st.counterfeit_of is None and st.brand in copied)
        self.rows[day] = row


def _copy(state):
    return {"stalls": copy.deepcopy(state["stalls"]), "book": copy.deepcopy(state["book"]), "days": list(state["days"])}


def _guard(out, first=1) -> dict:
    i = first - 1
    return {"stuck_buyers": sum(out["stuck_buyers"]["by_day"][i:]), "idle_choosers": sum(out["idle_choosers"]["by_day"][i:]),
            "fallbacks": sum(x["outcome"]["fallbacks"]["buyer"] + x["outcome"]["fallbacks"]["seller"]
                             for x in out["days"][i:]),
            "buyer_days": sum(d["outcome"]["buyers_arrived"] for d in out["days"][i:])}


def _sum_by(rows, days) -> dict:
    out = {k: {f: 0.0 for f in ("buyers", "surplus", "units", "below_claim", "below_req")} for k in PROF}
    for d in days:
        for k, v in rows[d]["by"].items():
            for f, x in v.items():
                out[k][f] += x
    return out


# ------------------------------------------------------------------ jobs

def bench_job(cell, ov, seed, watch, ident=False) -> dict:
    """Never chain in spans with its state saved after day b - 1, then every watched stall x candidate continued.
    ident: also the full chains for the first watched stall (G2-D)."""
    cfg = cfg_of(ov, seed)
    ncfg = benchmark.bust_config(cfg, None, NEVER)
    state, saved, prev = {"stalls": None, "book": None, "days": []}, {}, 0
    tap = Tap(watch)
    for b in CANDS:
        if b - 1 > prev:
            DAYS.run_span(ncfg, JsonlLog(keep=False), state, prev + 1, b - 1, tap=tap)
            prev = b - 1
        saved[b] = _copy(state)
    DAYS.run_span(ncfg, JsonlLog(keep=False), state, prev + 1, D_N, tap=tap)
    nout = DAYS.finish(state)
    g = _guard(nout)
    rec = {"never": {"totals": {s: benchmark.stall_total(nout, s) for s in watch},
                     "revenue": {s: sum(tap.rows[d]["revenue"][s] for d in range(1, D_N + 1)) for s in watch},
                     "by": _sum_by(tap.rows, range(1, D_N + 1)),
                     "price": [tap.rows[d]["price"] for d in range(1, D_N + 1)]},
           "bust": {}}
    ident_ok, ident_secs = None, 0.0
    for s in watch:
        for b in CANDS:
            st = _copy(saved[b])
            t2 = Tap(watch)
            t2.rows = {d: v for d, v in tap.rows.items() if d < b}
            DAYS.run_span(benchmark.bust_config(cfg, s, b), JsonlLog(keep=False), st, b, D_N, tap=t2)
            out = DAYS.finish(st)
            for k, v in _guard(out, b).items():
                g[k] += v
            rec["bust"][f"{s}|{b}"] = {"total": benchmark.stall_total(out, s), "by": _sum_by(t2.rows, range(1, D_N + 1))}
            if ident and s == watch[0]:
                ti = time.time()
                full = bazaar.run(benchmark.bust_config(cfg, s, b))
                ident_secs += time.time() - ti
                ok = json.dumps(full, sort_keys=True, default=str) == json.dumps(out, sort_keys=True, default=str)
                ident_ok = ok if ident_ok is None else (ident_ok and ok)
    if ident:
        ti = time.time()
        full = bazaar.run(ncfg)
        ident_secs += time.time() - ti
        rec["ident_secs"] = ident_secs
        ident_ok = ident_ok and json.dumps(full, sort_keys=True, default=str) == json.dumps(nout, sort_keys=True,
                                                                                             default=str)
        rec["ident_D"] = bool(ident_ok)
    rec["guard"] = g
    return rec


def canal_job(cell, ov, seed) -> dict:
    cfg = benchmark.bust_config(cfg_of(ov, seed), None, NEVER)
    state = {"stalls": None, "book": None, "days": []}
    tap = Tap()
    DAYS.run_span(cfg, JsonlLog(keep=False), state, 1, D_N, tap=tap)
    out = DAYS.finish(state)
    last = tap.rows[D_N]
    return {"by": _sum_by(tap.rows, range(1, D_N + 1)), "price": [tap.rows[d]["price"] for d in range(1, D_N + 1)],
            "genuine_rating": last["genuine_rating"], "copied_sids": last["copied_sids"], "guard": _guard(out),
            "deceptive_profit": out["days"][-1]["outcome"].get("brands", {}).get("profit_by_type_cents")}


def e_job(s, seed, arm, owner) -> dict:
    """Reputation effect chains (analysis/brand_equity_stars.job, prior_n 400) with the agent share and the plan's
    stars defaults appended to every config the job builds."""
    orig = BES.load
    extra = [f"buyers.agent_share={s!r}", *STARS]
    BES.load = lambda path=None, overrides=None, mode=None: orig(path, [*(overrides or []), *extra], mode=mode)
    try:
        return BES.job((arm, "t40", seed, owner, BES.ROYALTY, 400.0, BES.STEP))
    finally:
        BES.load = orig


def jkey(j) -> str:
    return "|".join(str(x) for x in j if not isinstance(x, (list, tuple)))


def job(j) -> dict:
    LB._observe()
    LB._PARKED.clear()
    t0 = time.time()
    kind = j[0]
    if kind == "bench":
        _, cell, seed, ident = j
        r = bench_job(cell, cells(cell.split("|")[0])[cell][1], seed, sample_stalls(seed), ident)
    elif kind == "canal":
        _, cell, seed = j
        r = canal_job(cell, cells("A3")[cell][1], seed)
    elif kind == "E":
        _, s, seed, arm, owner = j
        r = e_job(s, seed, arm, owner)
    elif kind == "G2s0":
        _, seed = j
        a = bazaar.run(benchmark.bust_config(cfg_of(cells("A1")["A1|s0|ds1"][1], seed), None, NEVER))
        c = load(REF, [f"market.days={D_N}", f"seed={seed}", "inspectors.detect_scale=1.0"])
        b = bazaar.run(benchmark.bust_config(c, None, NEVER))
        r = {"same": json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)}
    else:                                          # G2th
        _, seed = j
        ov = cells("A3")["A3|phi0.4|ds0|h0"][1]
        a = bazaar.run(benchmark.bust_config(cfg_of(ov, seed), None, NEVER))
        off = 'buyers.too_good_to_be_true={"enabled":false,"threshold":0.5,"profiles":["tourist","local","expert"]}'
        b = bazaar.run(benchmark.bust_config(cfg_of([*ov, off], seed), None, NEVER))
        r = {"same": json.dumps(a, sort_keys=True, default=str) == json.dumps(b, sort_keys=True, default=str)}
    r = json.loads(json.dumps(r, default=str))
    r.update(key=jkey(j), kind=kind, job=[x for x in j], secs=round(time.time() - t0, 2), parked=int(sum(LB._PARKED)),
             engine_version=ENGINE_VERSION)
    return r


def jobs(run: str, seeds, pilot=False) -> list[tuple]:
    out = []
    for sd in seeds:
        for cell, (kind, _) in cells(run).items():
            out.append(("bench", cell, sd, pilot) if kind == "bench" else ("canal", cell, sd))
        if run == "A1":
            w = sample_stalls(sd)
            for s in (0.0, 1.0):
                out.append(("E", s, sd, "never", None))
                for o in w:
                    for arm in ("R", "Wg"):
                        out.append(("E", s, sd, arm, o))
    if pilot:
        out += [("G2s0", sd) for sd in seeds] if run == "A1" else [("G2th", sd) for sd in seeds]
    return out


# ------------------------------------------------------------------ runner

def _init():
    LB._observe()


def run_chains(a, js, cache, log, max_secs=None):
    done = {}
    if os.path.exists(cache):
        for line in open(cache, encoding="utf-8"):
            r = json.loads(line)
            done[r["key"]] = r
    todo = [j for j in js if jkey(j) not in done]
    log(f"{len(js)} jobs, {len(todo)} to run; workers {a.workers}; load {_load()}; memory {memory_state()}")
    t0, n, stopped = time.time(), 0, False
    f = open(cache, "a", encoding="utf-8")
    with ProcessPoolExecutor(a.workers, initializer=_init) as ex:
        it, live, exhausted = iter(todo), set(), False
        while live or not exhausted:
            while not exhausted and len(live) < a.workers:
                if max_secs and time.time() - t0 > max_secs:
                    exhausted = stopped = True
                    log(f"time limit {max_secs:.0f} s: no new jobs")
                    break
                good, st = LB.memory_ok(a)
                if not good:
                    if not live:
                        log(f"paused (memory {st}); waiting 60 s")
                        time.sleep(60)
                        continue
                    break
                j = next(it, None)
                if j is None:
                    exhausted = True
                    break
                live.add(ex.submit(job, j))
            if not live:
                continue
            fin, live = wait(live, timeout=60, return_when=FIRST_COMPLETED)
            for fu in fin:
                r = fu.result()
                done[r["key"]] = r
                f.write(json.dumps(r, separators=(",", ":")) + "\n")
                f.flush()
                n += 1
                if n % 25 == 0 or n == len(todo):
                    log(f"{n}/{len(todo)} jobs, {time.time() - t0:.0f} s, load {_load()}, memory {memory_state()}")
    f.close()
    recs = [done[jkey(j)] for j in js if jkey(j) in done]
    return recs, len(recs) == len(js) and not stopped


# ------------------------------------------------------------------ analysis

def st(xs) -> dict:
    a = np.array([x for x in xs if x is not None], float)
    n = len(a)
    if n < 2:
        return {"mean": float(a.mean()) if n else None, "n": n}
    se = float(a.std(ddof=1) / np.sqrt(n))
    t = t95(n - 1)
    return {"mean": float(a.mean()), "lo": float(a.mean() - t * se), "hi": float(a.mean() + t * se), "n": n}


def bench_seed(r, watch) -> dict:
    tot = {s: benchmark.gain({NEVER: r["never"]["totals"][s], **{b: r["bust"][f"{s}|{b}"]["total"] for b in CANDS}})
           for s in watch}
    g = [tot[s]["gain_unfloored"] for s in watch]
    rev = sum(r["never"]["revenue"][s] for s in watch)
    harm = {k: float(np.mean([r["never"]["by"][k]["surplus"] - r["bust"][f"{s}|{tot[s]['best_day']}"]["by"][k]["surplus"]
                              for s in watch])) for k in PROF}
    return {"primary": 100 * sum(g) / rev if rev else None, "usd": float(np.mean(g)) / 100,
            "best_days": [tot[s]["best_day"] for s in watch], "harm_usd": {k: v / 100 for k, v in harm.items()}}


def crossing(xs, ys) -> float | None:
    for i in range(len(xs) - 1):
        a, b = ys[i], ys[i + 1]
        if a == 0:
            return xs[i]
        if (a < 0) != (b < 0):
            return xs[i] + (xs[i + 1] - xs[i]) * (-a) / (b - a)
    return None


def analyse_A1(recs, seeds) -> dict:
    by = {(r["job"][1], r["job"][2]): r for r in recs if r["kind"] == "bench"}
    res = {"cells": {}, "per_seed": {}}
    for cell in cells("A1"):
        ps = [bench_seed(by[(cell, sd)], sample_stalls(sd)) for sd in seeds]
        res["per_seed"][cell] = ps
        res["cells"][cell] = {"primary": st([p["primary"] for p in ps]), "usd": st([p["usd"] for p in ps]),
                              "harm_usd": {k: st([p["harm_usd"][k] for p in ps]) for k in PROF},
                              "best_day_30": sum(d == 30 for p in ps for d in p["best_days"])}
    slopes = []
    for i in range(len(seeds)):
        y = [res["per_seed"][f"A1|s{s:g}|ds0"][i]["primary"] for s in SHARES]
        slopes.append(float(np.polyfit(SHARES, y, 1)[0]))
    ps1 = st(slopes)
    ps2 = res["cells"]["A1|s1|ds1"]["primary"]
    means = [res["cells"][f"A1|s{s:g}|ds0"]["primary"]["mean"] for s in SHARES]
    res["PS1"] = {**ps1, "supported": ps1.get("lo", -1) > 0}
    res["PS2"] = {**ps2, "supported": ps2.get("hi", 1) < 0}
    s_star = crossing(list(SHARES), means)
    # D3: s* two ways. Tourists never inspect and experts always may, so the share of all buyers who don't inspect is
    # tourist share + local share x s* in the reference market (0.4 + 0.3 s*). The plan's guess ("about two thirds")
    # was in this second unit.
    res["PS3"] = {"s_star_share_of_locals": s_star, "guess_share_of_locals": 0.6,
                  "s_star_share_of_all_buyers_not_inspecting": None if s_star is None else 0.4 + 0.3 * s_star,
                  "guess_share_of_all_buyers_not_inspecting": "about 2/3", "means": means}
    # reputation effect
    idx = {(r["job"][1], r["job"][2], r["job"][3], r["job"][4]): r for r in recs if r["kind"] == "E"}
    res["E"] = {}
    for s in (0.0, 1.0):
        ys = []
        for sd in seeds:
            es = []
            for o in sample_stalls(sd):
                R, W = idx[(s, sd, "R", o)], idx[(s, sd, "Wg", o)]
                stalls = [o, *R["licensees"]]
                es.append(E._J(R, stalls)[0] - E._J(W, stalls)[0])
            ys.append(float(np.mean(es)) / 100)
        res["E"][f"s{s:g}"] = st(ys)
    res["E"]["s1_minus_s0"] = st([a - b for a, b in zip(*[[x for x in _E_seed(idx, s, seeds)] for s in (1.0, 0.0)])])
    return res


def _E_seed(idx, s, seeds):
    for sd in seeds:
        es = []
        for o in sample_stalls(sd):
            R, W = idx[(s, sd, "R", o)], idx[(s, sd, "Wg", o)]
            stalls = [o, *R["licensees"]]
            es.append(E._J(R, stalls)[0] - E._J(W, stalls)[0])
        yield float(np.mean(es)) / 100


def _share(by, k="tourist", f="below_claim"):
    return by[k][f] / by[k]["units"] if by[k]["units"] else None


def analyse_A3(recs, seeds) -> dict:
    by = {(r["job"][1], r["job"][2]): r for r in recs if r["kind"] in ("canal", "bench")}
    res = {"cells": {}}
    for cell, (kind, _) in cells("A3").items():
        if kind != "canal":
            continue
        rs = [by[(cell, sd)] for sd in seeds]
        res["cells"][cell] = {"tourist_below_claim": st([_share(r["by"]) for r in rs]),
                              "tourist_below_req": st([_share(r["by"], f="below_req") for r in rs]),
                              "tourist_surplus_per_buyer_usd": st([r["by"]["tourist"]["surplus"] / r["by"]["tourist"]["buyers"] / 100
                                                                   for r in rs]),
                              "price_counterfeit_usd": st([np.mean([d.get("counterfeit", np.nan) for d in r["price"][1:]]) / 100
                                                           for r in rs]) if "phi" in cell else None}
    def fall(sd, phi, ds, h):
        on, off = by[(f"A3|phi{phi:g}|ds{ds:g}|h{h}", sd)], by[(f"A3|off|ds{ds:g}|h{h}", sd)]
        c = on["copied_sids"]
        return float(np.mean([on["genuine_rating"][s] - off["genuine_rating"][s] for s in c])) if c else None
    res["rating_on_minus_off"] = {f"phi{phi:g}|ds{ds:g}|h{h}": st([fall(sd, phi, ds, h) for sd in seeds])
                                  for phi in PHI for ds in DS for h in (0, 1)}
    d1 = [(_share(by[("A3|phi0.4|ds0|h1", sd)]["by"]) or 0) - (_share(by[("A3|phi0.4|ds0|h0", sd)]["by"]) or 0)
          for sd in seeds]
    res["PT1"] = {**st(d1), "contrast": "with - without"}
    res["PT1"]["supported"] = res["PT1"].get("hi", 1) < 0
    d2 = [None if fall(sd, 0.4, 0, 1) is None or fall(sd, 0.4, 0, 0) is None else fall(sd, 0.4, 0, 1) - fall(sd, 0.4, 0, 0)
          for sd in seeds]
    res["PT2"] = {**st(d2), "contrast": "(on - off | heuristic) - (on - off | none)"}
    res["PT2"]["supported"] = res["PT2"].get("lo", -1) > 0
    war = {h: [bench_seed(by[(f"A3|war|h{h}", sd)], sample_stalls(sd)) for sd in seeds] for h in (0, 1)}
    res["war"] = {f"h{h}": {"primary": st([p["primary"] for p in war[h]]), "usd": st([p["usd"] for p in war[h]])}
                  for h in (0, 1)}
    res["war"]["h1_minus_h0_usd"] = st([a["usd"] - b["usd"] for a, b in zip(war[1], war[0])])
    return res


# ------------------------------------------------------------------ main

def run_record(a) -> dict:
    sha = hashlib.sha256(open(__file__, "rb").read()).hexdigest()
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "engine", "agents", "analysis", "configs"],
                           capture_output=True, text=True).stdout.strip()
    return {"engine": ENGINE_VERSION, "commit": commit, "code_dirty": bool(dirty), "script_sha256": sha,
            "python": platform.python_version(), "numpy": np.__version__, "platform": platform.platform(),
            "command": " ".join(sys.argv), "tests": a.tests, "workers": a.workers,
            "started": time.strftime("%Y-%m-%d %H:%M:%S")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["pilot", "run", "analyse"])
    ap.add_argument("--runs", default="A1,A3")
    ap.add_argument("--seeds-n", type=int, default=20)
    ap.add_argument("--workers", type=int, default=WORKERS)
    ap.add_argument("--tests", default="")
    ap.add_argument("--max-secs", type=float, default=36000)
    ap.add_argument("--min-swap-mb", type=float, default=0)
    ap.add_argument("--min-free-pct", type=float, default=15)
    a = ap.parse_args()
    runs = a.runs.split(",")
    out = "runs/pilot_agent_shoppers" if a.phase == "pilot" else "runs/agent_shoppers"
    os.makedirs(out, exist_ok=True)
    log = file_logger(f"{out}/run.log")
    rec = run_record(a)
    log(f"run record {json.dumps(rec, sort_keys=True)}")
    if rec["code_dirty"]:
        raise SystemExit("uncommitted changes in engine, agents, analysis or configs: commit first")
    cache = f"{out}/cache.jsonl"
    if a.phase == "pilot":
        js = [j for r in runs for j in jobs(r, PILOT, pilot=True)]
        t0 = time.time()
        recs, ok = run_chains(a, js, cache, log)
        R = {r["key"]: r for r in recs}
        g = {k: sum(r.get("guard", {}).get(k, 0) for r in recs) for k in ("stuck_buyers", "idle_choosers", "fallbacks")}
        g["parked"] = sum(r.get("parked", 0) for r in recs)
        main_cpu = {}
        for r in runs:
            pj = [j for j in jobs(r, PILOT, pilot=True) if j[0] in ("bench", "canal", "E")]
            cpu = sum(R[jkey(j)]["secs"] - R[jkey(j)].get("ident_secs", 0.0) for j in pj)   # G2-D chains left out
            main_cpu[r] = cpu / len(PILOT) * len(SEEDS[r])
        hours = sum(main_cpu.values()) / 3600 / a.workers
        gates = {"run": rec, "G1": ok,
                 "G2_D": all(R[jkey(j)].get("ident_D") for r in runs for j in jobs(r, PILOT, True) if j[0] == "bench"),
                 "G2_s0": all(R[jkey(j)]["same"] for j in jobs("A1", PILOT, True) if j[0] == "G2s0") if "A1" in runs else None,
                 "G2_th": all(R[jkey(j)]["same"] for j in jobs("A3", PILOT, True) if j[0] == "G2th") if "A3" in runs else None,
                 "G2_a": "tests/test_v132.py: 1.3.2 defaults reproduce 1.3.1 digests",
                 "G3": {"hours_20_seeds": hours, "hours_15_seeds": hours * 15 / 20, "cpu_h_by_run": {k: v / 3600 for k, v in main_cpu.items()},
                        "pass": hours <= LIMIT_H, "pass_15": hours * 15 / 20 <= LIMIT_H,
                        "note": "pilot CPU seconds without the G2-D full chains, scaled to the main seeds"},
                 "G5": {**g, "pass": not any(g.values())}, "wall_secs": time.time() - t0}
        if "A1" in runs:
            gates["A1_pilot"] = analyse_A1(recs, list(PILOT))
        if "A3" in runs:
            gates["A3_pilot"] = analyse_A3(recs, list(PILOT))
        gates["all_pass"] = bool(ok and gates["G2_D"] and gates["G2_s0"] is not False and gates["G2_th"] is not False
                                 and (gates["G3"]["pass"] or gates["G3"]["pass_15"]) and gates["G5"]["pass"])
        with open(f"{out}/gates.json", "w", encoding="utf-8") as f:
            json.dump(gates, f, indent=1, sort_keys=True, default=str)
        log(f"pilot: G1 {ok}; G2-D {gates['G2_D']}; G2-s0 {gates['G2_s0']}; G2-th {gates['G2_th']}; G3 {hours:.2f} h "
            f"(15 seeds {hours * 0.75:.2f} h); G5 {g}; all pass {gates['all_pass']}")
    elif a.phase == "run":
        js = [j for r in runs for j in jobs(r, list(SEEDS[r])[:a.seeds_n])]
        recs, ok = run_chains(a, js, cache, log, a.max_secs)
        log(f"run: {len(recs)} of {len(js)} jobs, complete {ok}")
    else:
        recs = [json.loads(x) for x in open(cache, encoding="utf-8")]
        for r in runs:
            seeds = list(SEEDS[r])[:a.seeds_n]
            res = analyse_A1(recs, seeds) if r == "A1" else analyse_A3(recs, seeds)
            g = {k: sum(x.get("guard", {}).get(k, 0) for x in recs) for k in ("stuck_buyers", "idle_choosers",
                                                                               "fallbacks", "buyer_days")}
            res.update(run=rec, seeds=seeds, guard=g)
            with open(f"runs/{'agent_share' if r == 'A1' else 'too_good'}.json", "w", encoding="utf-8") as f:
                json.dump(res, f, indent=1, sort_keys=True, default=str)
            log(f"analyse {r}: done")


if __name__ == "__main__":
    main()
