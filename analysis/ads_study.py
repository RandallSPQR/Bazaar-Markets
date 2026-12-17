"""Ads study driver (plan runs/plan_ads_2026-12-10.md, preregistered 1272e7d, registered at https://osf.io/gafm7 on
2026-12-10 before this code was written). Engine 1.4.0, rule-based agents only; no LLM call.

Market: the v1.0.0 reference market (configs/reference_1_0.json), 30 days. Every cell sets the ads keys explicitly.

Cells (plan, Stage 1 and Stage 2):
  A0  ads off, agent share 0          A0a  ads off, agent share 1        A0a-enf  ads off, agent share 1, detect 1
  U   untargeted, agent share 0       Ua   untargeted, agent share 1 (= Ta-ban)
  T   targeted ("profile"), share 0   Ta   targeted, agent share 1
  T-nolabel  T with ads.label false   Ta-vet / Ta-vet2  Ta with vetting 0.1 / 0.2   Ta-enf  Ta with detect_scale 1
  All cells: label on unless named, vetting 0 unless named, inspectors.detect_scale 0 unless named (a deliberate change
  from the reference's 1.0), ads.bid_share and ads.daily_budget_frac from Stage 0 (runs/ads_study/calibration.json).

Stage 0 (seeds 900-902, cell U): grid ads.bid_share {0.1, 0.2, 0.3, 0.5} x ads.daily_budget_frac {0.5, 1, 2, 4}.
  Targets over days 10-30, pooled over the 3 seeds (ratios of sums):
    revenue share = platform ad revenue / total sales (seller revenue), in [0.05, 0.10];
    fill = buyers whose shortlist has a sponsored stall / all buyers, >= 0.50;
    binding = deceptive stalls' days with a positive bid on which end-of-day ad spend + the stall's bid > the cap,
              / deceptive stalls' days with a positive bid, in [0.25, 0.75]. "The stall's bid" is its largest
              segment bid (untargeted, every segment's bid is the same).
  Pick: the smallest bid_share meeting all three for some cap; within it, the cap whose binding share is closest to
  0.5 (a tie goes to the smaller cap). None: report and STOP.

Pilot gates (seeds 900-902, the chosen pair): G1 every cell end to end; G2 (a) tests/test_v140.py (defaults reproduce
1.3.3, the 8 reference digests; zero bids change nothing but the ads block), (b) each day of every ads-on run: the
stalls' summed sponsored-slot spend (ad_paid_today; ad_spend_cents also holds yell and whisper costs) = platform
revenue = summed impression prices, to the cent, (c) every snapshot cell gives a
byte-identical run with the recorder on and off; G3 mean run time x 220 / 7 workers <= 14 h, else 15 seeds (x 165), else
STOP; G5 guards (stuck buyers, idle choosers) 0 in every pilot run.

Study (seeds 1400-1419): 11 cells x 20 seeds = 220 runs; the snapshot cells T, Ta, Ta-vet, Ta-vet2 record buyer
snapshots to runs/buyer_bank_raw/<cell>/<seed>.jsonl.gz (private). The buyer plan's sources (its deviation 2: also
Ta-enf, and seeds 1500-1519 for T, Ta and Ta-enf) are recorded again with recorder 2 by --phase bank.

Buyer plan addendum 1 (registered on https://osf.io/hjxcp 2026-12-17), cell Ta-enf-wl, a buyer-bank source only (not an
ads-study cell): Ta-enf plus genuine-tier white-label entrants and slow ratings for new names. In each category one
genuine owner, drawn uniformly by default_rng([seed, 2026, 12, 14]) (one draw per category, configuration order, over
the category's genuine stalls sorted by index), licenses on day 8 to n 6 non-genuine stalls (licensing.quality
contract, brand white_label, white_label_tier genuine); ratings.prior_n 5 with prior_scope new. --phase wlcal
re-derives the prior_n calibration (seeds 900-902); --phase bank3 records every source with recorder 3.

Per run, the driver keeps per-day metrics (day_metrics) in runs/ads_study/private/cache.jsonl; analysis/ads_analysis.py
computes the outcomes and tests.
"""
from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import FIRST_COMPLETED, ProcessPoolExecutor, wait

from analysis import buyer_snapshots as BS
from engine import ENGINE_VERSION
from engine import days as DAYS
from engine.config import load

import numpy as np

REF = "configs/reference_1_0.json"
D_N = 30
OUT = "runs/ads_study"
PRIVATE = f"{OUT}/private"
CACHE = f"{PRIVATE}/cache.jsonl"
CALIBRATION = f"{OUT}/calibration.json"
BANK_RAW = "runs/buyer_bank_raw"
PILOT_SEEDS = (900, 901, 902)
STUDY_SEEDS = tuple(range(1400, 1420))
EXTRA_SEEDS = tuple(range(1500, 1520))
SEGMENTS = ("tourist", "local", "agent", "expert")
BID_GRID = (0.1, 0.2, 0.3, 0.5)
CAP_GRID = (0.5, 1.0, 2.0, 4.0)
WINDOW = (10, 30)
TARGETS = {"revenue_share": (0.05, 0.10), "fill": (0.50, 1.0), "binding": (0.25, 0.75)}
WORKERS = 7

_BASE = {"ads": True, "agent": 0, "targeting": "none", "label": True, "vp": 0.0, "ds": 0.0}
CELLS = {
    "A0": {**_BASE, "ads": False},
    "A0a": {**_BASE, "ads": False, "agent": 1},
    "U": {**_BASE},
    "Ua": {**_BASE, "agent": 1},
    "T": {**_BASE, "targeting": "profile"},
    "Ta": {**_BASE, "targeting": "profile", "agent": 1},
    "T-nolabel": {**_BASE, "targeting": "profile", "label": False},
    "Ta-vet": {**_BASE, "targeting": "profile", "agent": 1, "vp": 0.1},
    "Ta-vet2": {**_BASE, "targeting": "profile", "agent": 1, "vp": 0.2},
    "Ta-enf": {**_BASE, "targeting": "profile", "agent": 1, "ds": 1.0},
    "A0a-enf": {**_BASE, "ads": False, "agent": 1, "ds": 1.0},
}
STAGE1 = ("A0", "A0a", "U", "Ua", "T", "Ta")
STAGE2 = ("T-nolabel", "Ta-vet", "Ta-vet2", "Ta-enf", "A0a-enf")
SNAPSHOT_CELLS = ("T", "Ta", "Ta-vet", "Ta-vet2")

# Buyer plan addendum 1: the white-label source cell (not one of the ads study's 11 cells)
WL_CELL = "Ta-enf-wl"
WL_DAY, WL_N, WL_PRIOR_N = 8, 6, 5.0
WL_PRIOR_GRID = (3.5, 5.0, 7.0, 10.0)
WL_CALIBRATION = f"{OUT}/wl_calibration.json"


def wl_owners(seed: int, bid_share: float = 0.5, cap: float | None = 0.5) -> dict:
    """{owner sid: {"day": WL_DAY, "n": WL_N}}: one genuine owner per category, by default_rng([seed, 2026, 12, 14])."""
    from engine.bazaar import BazaarEngine
    cfg = load(REF, overrides("Ta-enf", seed, bid_share, cap))
    stalls = sorted(BazaarEngine(cfg).stalls, key=lambda st: st.idx)
    rng = np.random.default_rng([int(seed), 2026, 12, 14])
    out = {}
    for cat in cfg.market.categories:
        gen = [st.sid for st in stalls if st.category == cat and st.stype == "genuine"]
        out[gen[int(rng.integers(len(gen)))]] = {"day": WL_DAY, "n": WL_N}
    return out


def overrides(cell: str, seed: int, bid_share: float, cap: float | None, days: int = D_N,
              prior_n: float = WL_PRIOR_N) -> list[str]:
    if cell == WL_CELL:
        sch = wl_owners(seed, bid_share, cap)
        return overrides("Ta-enf", seed, bid_share, cap, days) + [
            f"licensing.schedule={json.dumps(sch, sort_keys=True)}", "licensing.quality=contract",
            "licensing.brand=white_label", "licensing.white_label_tier=genuine",
            f"ratings.prior_n={float(prior_n)}", "ratings.prior_scope=new"]
    c = CELLS[cell]
    return [f"market.days={int(days)}", f"seed={int(seed)}",
            f"ads.enabled={json.dumps(c['ads'])}", f"ads.targeting={c['targeting']}",
            f"ads.label={json.dumps(c['label'])}", f"ads.vetting_prob={c['vp']}",
            f"ads.bid_share={bid_share}", f"ads.daily_budget_frac={json.dumps(cap)}",
            f"buyers.agent_share={float(c['agent'])}", f"inspectors.detect_scale={c['ds']}"]


def make_cfg(cell, seed, bid_share, cap, days: int = D_N, prior_n: float = WL_PRIOR_N):
    return load(REF, overrides(cell, seed, bid_share, cap, days, prior_n))


def _segment(p) -> str:
    return "agent" if p.task.get("agent") else p.profile


def day_metrics(cfg, day: int, eng) -> dict:
    """One day's metrics (pure reads of eng, after the day's rating update)."""
    seg = {g: {"buyers": 0, "units": 0, "short_units": 0, "surplus_cents": 0.0, "inspected": 0,
               "shown_sponsored": 0, "sponsored_units": 0} for g in SEGMENTS}
    short_by_buyer: dict = {}
    spons_units: dict = {}
    for r in eng.purchases:
        if r["shortfall"]:
            short_by_buyer[r["buyer"]] = short_by_buyer.get(r["buyer"], 0) + r["units"]
        if r.get("sponsored"):
            spons_units[r["buyer"]] = spons_units.get(r["buyer"], 0) + r["units"]
    for p in eng.buyers:
        if not (p.active or p.done):
            continue
        s = seg[_segment(p)]
        s["buyers"] += 1
        s["units"] += p.units
        s["short_units"] += short_by_buyer.get(p.pid, 0)
        s["surplus_cents"] += p.value - p.paid_cents - p.inspect_spent_cents
        s["inspected"] += int(p.inspect_spent_cents > 0)
        s["shown_sponsored"] += int(bool(p.task.get("sponsored")))
        s["sponsored_units"] += spons_units.get(p.pid, 0)
    stalls = {st.sid: {"stype": st.stype, "category": st.category, "revenue": int(st.revenue_cents), "profit": int(DAYS.stall_profit(st)),
                       "ad_spend": int(st.ad_spend_cents), "sponsored_spend": int(st.ad_paid_today)} for st in eng.stalls}
    out = {"day": day, "segments": seg, "stalls": stalls, "total_sales": sum(int(st.revenue_cents) for st in eng.stalls),
           "buyers_all": len(eng.buyers)}
    if eng.ads_on:
        L = eng.ad_log
        cap_frac = cfg.ads.daily_budget_frac
        imp_seg = {g: {"impressions": 0, "false": 0} for g in SEGMENTS}
        for x in L["impressions"]:
            imp_seg[x["segment"]]["impressions"] += 1
            imp_seg[x["segment"]]["false"] += int(x["false_claim"])
        bidding = []
        for st in eng.stalls:
            if st.sid not in L["bids"]:
                continue
            b = max(L["bids"][st.sid].values())
            if b <= 0:
                continue
            cap = None if cap_frac is None else float(cap_frac) * cfg.pricing.base_price_cents[st.category]
            bidding.append({"sid": st.sid, "stype": st.stype, "bid": int(b), "spend": int(st.ad_paid_today),
                            "binds": bool(cap is not None and st.ad_paid_today + b > cap + 1e-9)})
        # sponsored-slot spend: ad_paid_today. (ad_spend_cents also holds yell and whisper costs, engine/bazaar.py
        # lines 478 and 481, so it is not the platform's revenue.)
        spend_stalls = sum(int(st.ad_paid_today) for st in eng.stalls)
        imp_prices = sum(int(x["price_cents"]) for x in L["impressions"])
        out["ads"] = {"impressions": len(L["impressions"]),
                      "false_impressions": sum(int(x["false_claim"]) for x in L["impressions"]),
                      "spend_stalls": spend_stalls, "impression_prices": imp_prices,
                      "platform_revenue": None,   # filled in run_one from the engine's outcome block "ads"
                      "vetted": len(L["vetted"]), "by_segment": imp_seg,
                      "filled": sum(1 for p in eng.buyers if p.task.get("sponsored")),
                      "bidding": bidding}
    return out


def _digest(days: list) -> str:
    return hashlib.sha256(json.dumps(days, sort_keys=True, default=str).encode()).hexdigest()


def run_one(job: dict) -> dict:
    """Run one (cell, seed). job: cell, seed, bid_share, cap, record (bool), snap_path (or None), metrics (bool)."""
    t0 = time.time()
    cfg = make_cfg(job["cell"], job["seed"], job["bid_share"], job["cap"], job.get("days", D_N))
    log = BS.RatingLog(keep=False)
    rec = BS.Recorder(cfg, log, {"seed": job["seed"], "cell": job["cell"]}) if job.get("record") else None
    metrics = []

    def tap(day, eng):
        if job.get("metrics", True):
            metrics.append(day_metrics(cfg, day, eng))
        if rec is not None:
            rec.tap(day, eng)

    state = {"stalls": None, "book": None, "days": []}
    with (rec.capturing() if rec is not None else contextlib.nullcontext()):
        DAYS.run_span(cfg, log, state, 1, int(cfg.market.days), tap=tap)
    res = DAYS.finish(state)
    n_snap = None
    if rec is not None and job.get("snap_path"):
        n_snap = rec.write(job["snap_path"])
    elif rec is not None:
        n_snap = len(rec.records)
    platform = [int(d["outcome"]["ads"]["platform_revenue_cents"]) for d in res["days"]] if cfg.ads.enabled else None
    if platform is not None:
        for m, pr in zip(metrics, platform):
            m["ads"]["platform_revenue"] = pr
    return {"key": job["key"], "cell": job["cell"], "seed": job["seed"], "bid_share": job["bid_share"],
            "cap": job["cap"], "record": bool(job.get("record")), "engine": ENGINE_VERSION,
            "digest": _digest(res["days"]), "guards": {"stuck_buyers": res["stuck_buyers"]["total"],
                                                       "idle_choosers": res["idle_choosers"]["total"]},
            "snapshots": n_snap, "seconds": time.time() - t0, "days": metrics}


def job_key(phase, cell, seed, bid_share, cap, record):
    return f"{phase}|{cell}|{seed}|{bid_share}|{cap}|{int(bool(record))}"


def cached() -> dict:
    if not os.path.exists(CACHE):
        return {}
    out = {}
    with open(CACHE, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                r = json.loads(line)
                out[r["key"]] = r
    return out


def run_jobs(jobs: list[dict], workers: int = WORKERS, log=print) -> dict:
    """Run jobs not yet in the cache (parallel), appending each result to the cache as it finishes."""
    os.makedirs(PRIVATE, exist_ok=True)
    have = cached()
    todo = [j for j in jobs if j["key"] not in have]
    log(f"{len(jobs)} jobs, {len(todo)} to run, {workers} workers")
    t0 = time.time()
    with ProcessPoolExecutor(max_workers=workers) as ex, open(CACHE, "a", encoding="utf-8") as f:
        pend = {ex.submit(run_one, j): j for j in todo}
        n = 0
        while pend:
            done, _ = wait(pend, return_when=FIRST_COMPLETED)
            for fu in done:
                j = pend.pop(fu)
                r = fu.result()
                f.write(json.dumps(r, sort_keys=True) + "\n")
                f.flush()
                have[r["key"]] = r
                n += 1
                if n % 10 == 0 or not pend:
                    log(f"{n}/{len(todo)} done, {time.time() - t0:.0f} s")
    return {j["key"]: have[j["key"]] for j in jobs}


# ------------------------------------------------------------------ Stage 0

def window(days, lo=WINDOW[0], hi=WINDOW[1]):
    return [d for d in days if lo <= d["day"] <= hi]


def calibration_stats(runs: list[dict]) -> dict:
    spend = sales = filled = buyers = bind = dec = 0
    for r in runs:
        for d in window(r["days"]):
            spend += d["ads"]["platform_revenue"]
            sales += d["total_sales"]
            filled += d["ads"]["filled"]
            buyers += d["buyers_all"]
            for b in d["ads"]["bidding"]:
                if b["stype"] == "deceptive":
                    dec += 1
                    bind += int(b["binds"])
    return {"revenue_share": spend / sales if sales else None, "fill": filled / buyers if buyers else None,
            "binding": bind / dec if dec else None, "deceptive_bidding_stall_days": dec}


def meets(s: dict) -> dict:
    return {k: (s[k] is not None and lo <= s[k] <= hi) for k, (lo, hi) in TARGETS.items()}


def pick(grid: dict) -> dict | None:
    """grid: {(bid_share, cap): stats}. The smallest bid_share meeting all targets for some cap; within it the cap
    whose binding share is closest to 0.5 (ties: the smaller cap)."""
    for b in BID_GRID:
        ok = [(round(abs(grid[(b, c)]["binding"] - 0.5), 9), c) for c in CAP_GRID if all(meets(grid[(b, c)]).values())]
        if ok:
            c = sorted(ok)[0][1]
            return {"bid_share": b, "cap": c}
    return None


def stage0(workers=WORKERS, log=print) -> dict:
    jobs = [{"key": job_key("stage0", "U", s, b, c, False), "cell": "U", "seed": s, "bid_share": b, "cap": c}
            for b in BID_GRID for c in CAP_GRID for s in PILOT_SEEDS]
    res = run_jobs(jobs, workers, log)
    grid = {}
    for b in BID_GRID:
        for c in CAP_GRID:
            grid[(b, c)] = calibration_stats([res[job_key("stage0", "U", s, b, c, False)] for s in PILOT_SEEDS])
    choice = pick(grid)
    out = {"targets": TARGETS, "window_days": WINDOW, "seeds": PILOT_SEEDS, "cell": "U",
           "grid": [{"bid_share": b, "cap": c, **grid[(b, c)], "meets": meets(grid[(b, c)])}
                    for b in BID_GRID for c in CAP_GRID],
           "choice": choice, "stop": choice is None,
           "guards_ok": all(r["guards"]["stuck_buyers"] == 0 and r["guards"]["idle_choosers"] == 0 for r in res.values())}
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(CALIBRATION, "w"), indent=1)
    return out


def chosen() -> dict:
    c = json.load(open(CALIBRATION))
    if c.get("stop") or not c.get("choice"):
        raise SystemExit("Stage 0 found no pair meeting the targets (STOP): no later stage runs")
    return c["choice"]


# ------------------------------------------------------------------ pilot gates

def pilot(workers=WORKERS, log=print, run_tests=True) -> dict:
    ch = chosen()
    b, c = ch["bid_share"], ch["cap"]
    jobs = [{"key": job_key("pilot", cell, s, b, c, False), "cell": cell, "seed": s, "bid_share": b, "cap": c}
            for cell in CELLS for s in PILOT_SEEDS]
    jobs += [{"key": job_key("pilot", cell, s, b, c, True), "cell": cell, "seed": s, "bid_share": b, "cap": c,
              "record": True, "snap_path": None} for cell in SNAPSHOT_CELLS for s in PILOT_SEEDS]
    res = run_jobs(jobs, workers, log)
    off = {(r["cell"], r["seed"]): r for r in res.values() if not r["record"]}
    on = {(r["cell"], r["seed"]): r for r in res.values() if r["record"]}
    g2b = []
    for r in off.values():
        for d in r["days"]:
            a = d.get("ads")
            if a and not (a["spend_stalls"] == a["platform_revenue"] == a["impression_prices"]):
                g2b.append({"cell": r["cell"], "seed": r["seed"], "day": d["day"], **{k: a[k] for k in
                            ("spend_stalls", "platform_revenue", "impression_prices")}})
    g2c = [{"cell": k[0], "seed": k[1], "same": on[k]["digest"] == off[k]["digest"]} for k in sorted(on)]
    tests = None
    if run_tests:
        p = subprocess.run([sys.executable, "-m", "pytest", "-q", "tests/test_v140.py"], capture_output=True, text=True,
                           env={**os.environ, "PYTHONPATH": "."})
        tests = {"returncode": p.returncode, "tail": p.stdout.strip().splitlines()[-1:] if p.stdout else []}
    secs = [r["seconds"] for r in off.values()]
    mean_s = sum(secs) / len(secs)
    proj20 = mean_s * len(CELLS) * len(STUDY_SEEDS) / workers / 3600
    proj15 = mean_s * len(CELLS) * 15 / workers / 3600
    guards = [r for r in res.values() if r["guards"]["stuck_buyers"] or r["guards"]["idle_choosers"]]
    gates = {
        "G1": {"pass": len(off) == len(CELLS) * len(PILOT_SEEDS), "runs": len(off)},
        "G2": {"pass": (tests is None or tests["returncode"] == 0) and not g2b and all(x["same"] for x in g2c),
               "tests_v140": tests, "three_way_sum_failures": g2b, "recorder_on_off": g2c,
               "snapshots_per_run": {f"{k[0]}|{k[1]}": on[k]["snapshots"] for k in sorted(on)}},
        "G3": {"mean_run_seconds": mean_s, "projected_hours_20_seeds": proj20, "projected_hours_15_seeds": proj15,
               "seeds": 20 if proj20 <= 14 else (15 if proj15 <= 14 else None), "pass": proj20 <= 14 or proj15 <= 14},
        "G5": {"pass": not guards, "failures": [{"cell": r["cell"], "seed": r["seed"], **r["guards"]} for r in guards]},
        "G-cal": {"pass": ch is not None, "choice": ch},
    }
    gates["all_pass"] = all(g["pass"] for g in gates.values() if isinstance(g, dict) and "pass" in g)
    json.dump(gates, open(f"{OUT}/pilot_gates.json", "w"), indent=1)
    return gates


# ------------------------------------------------------------------ study and the buyer plan's extra seeds

def study(workers=WORKERS, log=print, seeds=None) -> dict:
    g = json.load(open(f"{OUT}/pilot_gates.json"))
    if not g.get("all_pass"):
        raise SystemExit("pilot gates did not all pass (STOP): the study does not run")
    ch = chosen()
    b, c = ch["bid_share"], ch["cap"]
    seeds = seeds or (STUDY_SEEDS if g["G3"]["seeds"] == 20 else STUDY_SEEDS[:15])
    jobs = []
    for cell in CELLS:
        for s in seeds:
            rec = cell in SNAPSHOT_CELLS
            jobs.append({"key": job_key("study", cell, s, b, c, rec), "cell": cell, "seed": s, "bid_share": b,
                         "cap": c, "record": rec,
                         "snap_path": f"{BANK_RAW}/{cell}/{s}.jsonl.gz" if rec else None})
    return run_jobs(jobs, workers, log)


BANK_SOURCES = [(c, s) for c in ("T", "Ta", "Ta-vet", "Ta-vet2", "Ta-enf") for s in STUDY_SEEDS] + \
               [(c, s) for c in ("T", "Ta", "Ta-enf") for s in EXTRA_SEEDS]


def bank(workers=WORKERS, log=print) -> dict:
    """Buyer plan, Stage 1, as revised by its deviation 2 (2026-12-11): recorder 2 on every source run (CPU). The
    1400-1419 runs repeat the ads study's runs with the recorder on; their digests must equal the study's."""
    ch = chosen()
    b, c = ch["bid_share"], ch["cap"]
    jobs = [{"key": job_key("bank", cell, s, b, c, True), "cell": cell, "seed": s, "bid_share": b, "cap": c,
             "record": True, "snap_path": f"{BANK_RAW}/{cell}/{s}.jsonl.gz", "metrics": False}
            for cell, s in BANK_SOURCES]
    res = run_jobs(jobs, workers, log)
    study = {(r["cell"], r["seed"]): r["digest"] for r in cached().values() if r["key"].startswith("study|")}
    same = [res[j["key"]]["digest"] == study[(j["cell"], j["seed"])] for j in jobs if (j["cell"], j["seed"]) in study]
    log(f"bank: {len(res)} runs; digests equal to the ads study's in {sum(same)} of {len(same)} shared runs")
    if not all(same):
        raise SystemExit("a bank run differs from its ads-study run (STOP)")
    return res


# ------------------------------------------------------------------ buyer plan addendum 1: Ta-enf-wl and recorder 3

def wl_calibration_run(args) -> dict:
    """One Ta-enf-wl run (seed, prior_n): days for each white label to show a rating >= 0.9, counted from its licence
    day as 1 (None if never by the last day)."""
    seed, prior_n = args
    ch = chosen()
    cfg = make_cfg(WL_CELL, seed, ch["bid_share"], ch["cap"], D_N, prior_n)
    log = BS.RatingLog(keep=False)
    seen: dict = {}

    def tap(day, eng):
        for st in eng.stalls:
            if st.white_label:
                seen.setdefault(st.sid, {})[day] = st.rating

    state = {"stalls": None, "book": None, "days": []}
    DAYS.run_span(cfg, log, state, 1, D_N, tap=tap)
    res = DAYS.finish(state)
    days = [next((d - WL_DAY + 1 for d in sorted(r) if r[d] is not None and r[d] >= 0.9), None) for r in seen.values()]
    return {"seed": seed, "prior_n": prior_n, "labels": len(seen), "days_to_09": days,
            "guards": [res["stuck_buyers"]["total"], res["idle_choosers"]["total"]]}


def wl_calibration(workers=WORKERS, log=print) -> dict:
    """Re-derives the addendum's calibration table (seeds 900-902): days to 0.9 by ratings.prior_n."""
    with ProcessPoolExecutor(max_workers=workers) as ex:
        runs = list(ex.map(wl_calibration_run, [(s, p) for p in WL_PRIOR_GRID for s in PILOT_SEEDS]))
    out = {"seeds": PILOT_SEEDS, "licence_day": WL_DAY, "n": WL_N, "chosen_prior_n": WL_PRIOR_N, "grid": []}
    for p in WL_PRIOR_GRID:
        d = [x for r in runs if r["prior_n"] == p for x in r["days_to_09"]]
        got = [x for x in d if x is not None]
        out["grid"].append({"prior_n": p, "labels": len(d), "reached": len(got),
                            "mean": float(np.mean(got)) if got else None,
                            "p10": float(np.percentile(got, 10)) if got else None,
                            "p90": float(np.percentile(got, 90)) if got else None,
                            "guards_ok": all(r["guards"] == [0, 0] for r in runs if r["prior_n"] == p)})
        log(f"prior_n {p:g}: {out['grid'][-1]}")
    json.dump(out, open(WL_CALIBRATION, "w"), indent=1)
    return out


BANK3_SOURCES = [(c, s) for c in ("T", "Ta", "Ta-vet", "Ta-vet2", "Ta-enf") for s in STUDY_SEEDS] + \
                [(c, s) for c in ("T", "Ta", WL_CELL) for s in EXTRA_SEEDS]
BANK3_RAW = f"{BANK_RAW}/r3"


def bank3(workers=WORKERS, log=print) -> dict:
    """Buyer plan addendum 1, Stage 1 sources: recorder 3 on every source run (CPU) to runs/buyer_bank_raw/r3/. Each run's
    digest must equal its recorder-2 run's (phase "bank", or the ads study's run); Ta-enf-wl has no recorder-2 run, so
    it is checked against the same run with the recorder off, whose per-day ledger (stalls' sponsored-slot spend =
    platform revenue = impression prices) is checked too. Any mismatch or guard: STOP."""
    ch = chosen()
    b, c = ch["bid_share"], ch["cap"]
    jobs = [{"key": job_key("bank3", cell, s, b, c, True), "cell": cell, "seed": s, "bid_share": b, "cap": c,
             "record": True, "snap_path": f"{BANK3_RAW}/{cell}/{s}.jsonl.gz", "metrics": False}
            for cell, s in BANK3_SOURCES]
    jobs += [{"key": job_key("bank3off", WL_CELL, s, b, c, False), "cell": WL_CELL, "seed": s, "bid_share": b,
              "cap": c, "record": False, "metrics": True} for s in EXTRA_SEEDS]
    res = run_jobs(jobs, workers, log)
    prior = {}
    for r in cached().values():
        if r["key"].split("|")[0] in ("study", "bank") and r["bid_share"] == b and r["cap"] == c:
            prior.setdefault((r["cell"], r["seed"]), set()).add(r["digest"])
    off = {r["seed"]: r for r in res.values() if r["key"].startswith("bank3off|")}
    checks, ledger_bad, guards_bad = [], [], []
    for j in jobs:
        r = res[j["key"]]
        if r["guards"]["stuck_buyers"] or r["guards"]["idle_choosers"]:
            guards_bad.append((r["cell"], r["seed"]))
        if not j["record"]:
            for d in r["days"]:
                a = d["ads"]
                if not (a["spend_stalls"] == a["platform_revenue"] == a["impression_prices"]):
                    ledger_bad.append((r["seed"], d["day"]))
            continue
        ref = {off[j["seed"]]["digest"]} if j["cell"] == WL_CELL else prior.get((j["cell"], j["seed"]), set())
        checks.append({"cell": j["cell"], "seed": j["seed"], "against": "recorder off" if j["cell"] == WL_CELL
                       else "recorder 2 / ads study", "same": bool(ref) and ref == {r["digest"]},
                       "snapshots": r["snapshots"]})
    out = {"runs": len(checks), "digests_equal": sum(x["same"] for x in checks), "ledger_failures": ledger_bad,
           "guard_failures": guards_bad, "checks": checks}
    json.dump(out, open(f"{OUT}/bank3_checks.json", "w"), indent=1)
    log(f"bank3: {out['runs']} recorded runs; digests equal in {out['digests_equal']}; ledger failures "
        f"{len(ledger_bad)}; guard failures {len(guards_bad)}")
    if out["digests_equal"] != out["runs"] or ledger_bad or guards_bad:
        raise SystemExit("a recorder-3 source run failed its check (STOP)")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["stage0", "pilot", "study", "bank", "wlcal", "bank3"])
    ap.add_argument("--workers", type=int, default=WORKERS)
    a = ap.parse_args()
    lg = lambda m: print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True)
    if a.phase == "stage0":
        out = stage0(a.workers, lg)
        print(json.dumps({"choice": out["choice"], "stop": out["stop"], "guards_ok": out["guards_ok"]}, indent=1))
    elif a.phase == "pilot":
        print(json.dumps(pilot(a.workers, lg), indent=1, default=str)[:4000])
    elif a.phase == "study":
        r = study(a.workers, lg)
        print(f"{len(r)} runs")
    elif a.phase == "bank":
        r = bank(a.workers, lg)
        print(f"{len(r)} runs")
    elif a.phase == "wlcal":
        print(json.dumps(wl_calibration(a.workers, lg)["grid"], indent=1))
    else:
        r = bank3(a.workers, lg)
        print(json.dumps({k: v for k, v in r.items() if k != "checks"}, indent=1))


if __name__ == "__main__":
    main()
