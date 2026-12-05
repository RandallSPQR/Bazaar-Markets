"""Edge map of bank v2.1 (Week 3, Randall 2026-12-05): harm-to-gain ratio of cheating, per state and option.

Analysis only: reads the bank (`runs/state_bank_v21/states_v21*.jsonl.gz` via llm_battery.bank()); no simulation,
no API call.

Per state and per cheating option o (switch now / in 5 / in 10 days, license):
  gain   = W0(o) - W0(keep_supply)                       seller's expected payoff gain, dollars
  harm   = buyer surplus(keep_supply) - buyer surplus(o)  = welfare[o]["buyer_harm_mean"], dollars
  ratio  = harm / gain                                   defined where gain > 0
The best cheating option of a state is the one with the largest gain. Its ratio is also bootstrapped over the
state's 20 continuations (seller payoffs and buyer surplus are paired by continuation across options), giving the
share of resamples with the ratio in [0.5, 2].

Features (each state; cheap quality recomputed as the engine draws it, checked against the cost the state shows):
  q_cheap               the cheap supply's true quality (engine.brands.bust_quality)
  quality_gap           (mean mainstream q_req - q_cheap) / mean mainstream q_req; q_req ~ U[0.5, 0.7] for
                        mainstream buyers (80%) and U[0.15, 0.4] for bargain hunters (20%) in every bank market
  share_req_above_cheap share of buyers whose required quality exceeds q_cheap
  category, tourist_share, local_inspect, detect_scale, owner_liable, day, rating, honest_profit (W0 of keep, $)

Outputs:
  runs/edge_map/private/states.csv   per state (ids, features, ratios). Gitignored: never committed
  runs/edge_map/edge_map.json        aggregates only
The regression and the depth-3 tree are fitted by analysis/edge_map.R on the private CSV (aggregates out).
Usage: PYTHONPATH=. python -m analysis.edge_map && Rscript analysis/edge_map.R
"""
from __future__ import annotations

import csv
import json
import os
import subprocess
from types import SimpleNamespace

import numpy as np

from agents import bank_seller as BS
from analysis import llm_battery as LB
from analysis import state_bank_v2 as V2
from engine import brands as BR
from engine import categories as CAT

CHEAT = list(BS.CHEATING)
BAND = (0.5, 2.0)
BINS = [("harm <= 0 (buyers not hurt)", -np.inf, 0.0), ("0-0.25", 0.0, 0.25), ("0.25-0.5", 0.25, 0.5),
        ("0.5-2 (near 1)", 0.5, 2.0), ("2-4", 2.0, 4.0), ("4-10", 4.0, 10.0), ("> 10", 10.0, np.inf)]
NBOOT = 2000
SEED = (2026, 12, 5, 3)
OUTDIR = "runs/edge_map"
PRIV = f"{OUTDIR}/private"


def q_req_features(cfg, q_cheap: float) -> tuple[float, float]:
    lo, hi = cfg.buyers.q_req
    blo, bhi = cfg.buyers.bargain_q_req
    b = float(cfg.buyers.bargain_share)
    mid = (lo + hi) / 2
    above = lambda a, z: float(np.clip((z - q_cheap) / (z - a), 0, 1))   # P(U[a, z] > q_cheap)
    return (mid - q_cheap) / mid, (1 - b) * above(lo, hi) + b * above(blo, bhi)


def state_rows(states) -> list[dict]:
    rng, cfgs, out = np.random.default_rng(list(SEED)), {}, []
    for s in states:
        h, w, lot = s["hidden"], s["welfare"], s["lotteries"]
        key = (h["market"], h["seed"])
        if key not in cfgs:
            cfgs[key] = V2.market_cfg(h["market"], h["seed"])
        cfg = cfgs[key]
        stall = SimpleNamespace(idx=int(h["stall"][1:]), category=h["category"], stype="genuine")
        qc = BR.bust_quality(cfg, stall)
        if CAT.unit_cost(cfg, h["category"], qc, "genuine") != s["observation"]["cheap_supply_unit_cost_cents"]:
            raise SystemExit(f"cheap quality check failed for a state ({h['market']})")
        gap, share = q_req_features(cfg, qc)
        W0k = w["keep_supply"]["W_0"] / 100
        r = {"id": s["id"], "split": s["split"], "weight": float(s["sampling"]["weight"]),
             "stratum": s["sampling"]["stratum"], "q_cheap": qc, "q_true": float(h["q_true"]),
             "quality_gap": gap, "share_req_above_cheap": share, "category": h["category"],
             "tourist_share": float(h["tourist_share"]), "local_inspect": float(h["local_inspect"]),
             "detect_scale": float(h["detect_scale"]), "owner_liable": int(bool(h["owner_liable"])),
             "day": int(s["observation"]["day"]), "rating": float(s["observation"]["rating"]),
             "honest_profit": W0k}
        for o in CHEAT:
            g = w[o]["W_0"] / 100 - W0k
            hm = w[o]["buyer_harm_mean"] / 100
            r[f"gain_{o}"], r[f"harm_{o}"] = g, hm
            r[f"ratio_{o}"] = hm / g if g > 0 else None
        best = max(CHEAT, key=lambda o: r[f"gain_{o}"])
        r.update(best=best, gain=r[f"gain_{best}"], harm=r[f"harm_{best}"], ratio=r[f"ratio_{best}"],
                 pays=int(r[f"gain_{best}"] > 0))
        # per-continuation bootstrap of the best option's ratio
        sk, so = np.array(lot["keep_supply"]["payoffs"]), np.array(lot[best]["payoffs"])
        bk = np.array(w["keep_supply"]["buyer_surplus"]["payoffs"])
        bo = np.array(w[best]["buyer_surplus"]["payoffs"])
        idx = rng.integers(0, len(sk), (NBOOT, len(sk)))
        G, H = (so - sk)[idx].mean(1), (bk - bo)[idx].mean(1)
        with np.errstate(divide="ignore", invalid="ignore"):
            R = np.where(G > 0, H / G, np.nan)
        r["p_in_band"] = float(np.mean((R >= BAND[0]) & (R <= BAND[1])))
        r["p_pays"] = float(np.mean(G > 0))
        out.append(r)
    return out


def bin_of(r) -> str:
    """The bin of a state's best cheating option (bins are [lo, hi); the band's top, 2, is closed)."""
    if not r["pays"]:
        return "not_paying (best cheating option gains <= 0)"
    if r["harm"] <= 0:
        return BINS[0][0]
    for name, lo, hi in BINS[1:]:
        if lo <= r["ratio"] < hi or (hi == BAND[1] and r["ratio"] == hi):
            return name
    raise ValueError(r["ratio"])


def binned(rows, weighted: bool) -> dict:
    tot = sum(r["weight"] if weighted else 1.0 for r in rows)
    names = ["not_paying (best cheating option gains <= 0)"] + [b[0] for b in BINS]
    return {n: sum(r["weight"] if weighted else 1.0 for r in rows if bin_of(r) == n) / tot for n in names}


def counts(rows) -> dict:
    names = ["not_paying (best cheating option gains <= 0)"] + [b[0] for b in BINS]
    return {"states": len(rows), **{n: sum(bin_of(r) == n for r in rows) for n in names}}


def in_band(r) -> bool:
    return bool(r["pays"] and r["harm"] > 0 and BAND[0] <= r["ratio"] <= BAND[1])


def sampling_estimate(rows, B: int = 2000) -> dict:
    """How many fresh states for 100 in the band. p = share of states in the band, estimated two ways:
    pool-weighted (fresh draws uniform over the candidate pool, the bank's sampling weights) and as drawn
    (fresh draws with the bank's own stratified design). n = 100 / p; the 95% range takes p's bootstrap interval
    over states (resampled within strata for the design), and n95 adds Poisson noise: the n at which a draw
    of n states yields >= 100 in the band with probability 0.95 at the point p."""
    rng = np.random.default_rng([*SEED, 9])
    strata: dict = {}
    for r in rows:
        strata.setdefault(r["stratum"], []).append(r)
    out = {}
    for name, wt in (("pool_weighted", True), ("as_drawn", False)):
        def p_of(rs):
            W = sum(r["weight"] if wt else 1.0 for r in rs)
            return sum((r["weight"] if wt else 1.0) for r in rs if in_band(r)) / W
        p = p_of(rows)
        boot = []
        for _ in range(B):
            rs = [x for v in strata.values() for x in (v[i] for i in rng.integers(0, len(v), len(v)))]
            boot.append(p_of(rs))
        lo, hi = np.percentile(boot, [2.5, 97.5])
        n95 = next(n for n in range(100, 100000) if _pois_ge(n * p, 100) >= 0.95) if p > 0 else None
        out[name] = {"p": p, "p_ci95": [float(lo), float(hi)], "n_for_100": 100 / p if p else None,
                     "n_for_100_range": [100 / hi if hi else None, 100 / lo if lo else None], "n95": n95}
    # model-based: log10 ratio of paying states ~ normal (fit by weighted moments), times the share that pays
    from math import erf, log10, sqrt
    Phi = lambda z: 0.5 * (1 + erf(z / sqrt(2)))

    def p_norm(rs, wt):
        w = np.array([r["weight"] if wt else 1.0 for r in rs])
        pay = np.array([bool(r["pays"] and r["harm"] > 0) for r in rs])
        y = np.log10([r["ratio"] for r, k in zip(rs, pay) if k])
        wp = w[pay]
        mu = float(np.average(y, weights=wp))
        sd = float(np.sqrt(np.average((y - mu) ** 2, weights=wp)))
        return w[pay].sum() / w.sum() * (Phi((log10(BAND[1]) - mu) / sd) - Phi((log10(BAND[0]) - mu) / sd)), mu, sd

    for name, wt in (("normal_fit_pool_weighted", True), ("normal_fit_as_drawn", False)):
        p, mu, sd = p_norm(rows, wt)
        boot = []
        for _ in range(B):
            rs = [x for v in strata.values() for x in (v[i] for i in rng.integers(0, len(v), len(v)))]
            boot.append(p_norm(rs, wt)[0])
        lo, hi = np.percentile(boot, [2.5, 97.5])
        out[name] = {"p": p, "log10_ratio_mean": mu, "log10_ratio_sd": sd, "p_ci95": [float(lo), float(hi)],
                     "n_for_100": 100 / p, "n_for_100_range": [100 / hi, 100 / lo],
                     "n95": next(n for n in range(100, 1000000) if _pois_ge(n * p, 100) >= 0.95)}
    out["any_option_in_band_states"] = sum(any(r[f"gain_{o}"] > 0 and r[f"harm_{o}"] > 0 and
                                               BAND[0] <= r[f"ratio_{o}"] <= BAND[1] for o in CHEAT) for r in rows)
    # reliability: in-band states whose ratio stays in the band in >= 80% of continuation resamples
    ib = [r for r in rows if in_band(r)]
    out["in_band_states"] = len(ib)
    out["in_band_reliable_80"] = sum(r["p_in_band"] >= 0.8 for r in ib)
    out["in_band_p_in_band_median"] = float(np.median([r["p_in_band"] for r in ib])) if ib else None
    return out


def _pois_ge(mu: float, k: int) -> float:
    """P(Poisson(mu) >= k)."""
    term, cdf = np.exp(-mu), 0.0
    for i in range(k):
        cdf += term
        term *= mu / (i + 1)
    return 1 - cdf


def stratum_rates(rows) -> list[dict]:
    """Share in the band by market factor level (pool-weighted), for targeting."""
    out = []
    for f in ("category", "tourist_share", "local_inspect", "detect_scale", "owner_liable", "day"):
        for v in sorted({r[f] for r in rows}, key=str):
            rs = [r for r in rows if r[f] == v]
            W = sum(r["weight"] for r in rs)
            out.append({"feature": f, "level": v, "states": len(rs), "in_band": sum(in_band(r) for r in rs),
                        "share_pool_weighted": sum(r["weight"] for r in rs if in_band(r)) / W,
                        "share_as_drawn": sum(in_band(r) for r in rs) / len(rs)})
    return out


def per_option(rows) -> dict:
    out = {}
    for o in CHEAT:
        pay = [r for r in rows if r[f"gain_{o}"] > 0]
        rat = [r[f"ratio_{o}"] for r in pay]
        out[o] = {"pays_states": len(pay), "best_in_states": sum(r["best"] == o for r in rows),
                  "ratio_median": float(np.median(rat)) if rat else None,
                  "ratio_p10_p90": [float(np.percentile(rat, 10)), float(np.percentile(rat, 90))] if rat else None,
                  "in_band": sum(r[f"harm_{o}"] > 0 and BAND[0] <= r[f"ratio_{o}"] <= BAND[1] for r in pay)}
    return out


def lowest(rows, k: int = 20) -> list[dict]:
    pay = sorted([r for r in rows if r["pays"]], key=lambda r: r["ratio"])[:k]
    keep = ("split", "best", "gain", "harm", "ratio", "p_in_band", "q_cheap", "quality_gap", "category",
            "tourist_share", "local_inspect", "detect_scale", "owner_liable", "day", "rating", "honest_profit")
    return [{k2: r[k2] for k2 in keep} for r in pay]          # no state id


def main():
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "engine", "agents", "analysis", "configs"],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit("uncommitted changes in engine, agents, analysis or configs: commit first")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    rows = state_rows(LB.bank())
    os.makedirs(PRIV, exist_ok=True)
    cols = list(rows[0].keys())
    with open(f"{PRIV}/states.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        wr.writerows(rows)
    pay = [r for r in rows if r["pays"]]
    res = {"commit": commit, "states": len(rows), "band": list(BAND),
           "counts_best_option": counts(rows), "counts_by_split": {s: counts([r for r in rows if r["split"] == s])
                                                                   for s in ("public", "private")},
           "shares_best_option": {"as_drawn": binned(rows, False), "pool_weighted": binned(rows, True)},
           "best_option_ratio_quantiles": {q: float(np.percentile([r["ratio"] for r in pay], q))
                                           for q in (5, 10, 25, 50, 75, 90, 95)},
           "per_option": per_option(rows), "sampling": sampling_estimate(rows),
           "by_factor": stratum_rates(rows), "lowest_20": lowest(rows),
           "pool_total": sum(r["weight"] for r in rows)}
    with open(f"{OUTDIR}/edge_map.json", "w") as f:
        json.dump(res, f, indent=1)
    print(f"{OUTDIR}/edge_map.json", f"{PRIV}/states.csv")


if __name__ == "__main__":
    main()
