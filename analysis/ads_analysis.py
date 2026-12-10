"""Ads study analysis (plan runs/plan_ads_2026-12-10.md, preregistered 1272e7d, registered https://osf.io/gafm7).
Written before any Stage 1 or Stage 2 run (only Stage 0 calibration runs existed).

Per run, over days 10-30 (ratios of sums over the window):
  1. deceptive share of sponsored impressions: impressions whose claim was false at the impression (the ads log's
     false_claim flag) / all sponsored impressions;
  2. shortfall share by segment (tourist, local = human local, agent = agent shopper, expert): units bought below the
     buyer's required quality / units bought;
  3. surplus per buyer by segment, dollars: (value - paid - inspection spent) / buyers arrived / 100;
  4. genuine stalls' profit (net of all ad spend, the engine's stall profit) / the same stalls' revenue in the matching
     ads-off cell, same seed: A0 for A0, U, T, T-nolabel; A0a for A0a, Ua, Ta, Ta-vet, Ta-vet2; A0a-enf for Ta-enf
     and A0a-enf;
  5. platform ad revenue / total sales (all stalls' revenue);
  plus locals' inspection rate (human locals who inspected / human locals arrived), the fill share, and the deceptive
  stall share (deceptive-type stalls / all stalls on day 10) that PA1 compares against.

Confirmatory family (Holm, alpha 0.05; per-seed paired differences, mean and unadjusted 95% t interval; each
prediction is directional, so its p is one-sided, from Student's t with n - 1 df):
  PA1  cell U: outcome 1 - the deceptive stall share > 0 (the seed's own share of deceptive-type stalls on day 10,
       fixed within the seed; the configured 0.3 is reported alongside)
  PA2  T - U: tourists' shortfall share > 0
  PA3  Ta - Ua: agent shoppers' shortfall share > 0
  PR1  Ta-vet - Ta: outcome 1 < 0
  PR2  Ta-ban - Ta (Ta-ban = Ua): agent shoppers' shortfall share < 0
Exploratory: PA4 and PR3 as listed in the plan (estimates and intervals, no tests).

Usage: --stage 1 (Stage 1 summary, checkpoint C2), --stage 2 (Stage 2 summary, C3), --stage all.
"""
from __future__ import annotations

import argparse
import json
import math
import os

import numpy as np

from analysis import ads_study as AS
from engine.metrics import t95

ALPHA = 0.05
MATCH_OFF = {"A0": "A0", "U": "A0", "T": "A0", "T-nolabel": "A0",
             "A0a": "A0a", "Ua": "A0a", "Ta": "A0a", "Ta-vet": "A0a", "Ta-vet2": "A0a",
             "Ta-enf": "A0a-enf", "A0a-enf": "A0a-enf"}
OUTCOMES = ["deceptive_share_sponsored", "fill", "platform_share", "genuine_profit_share", "locals_inspection_rate",
            "deceptive_stall_share"] + [f"shortfall_{g}" for g in AS.SEGMENTS] + [f"surplus_{g}" for g in AS.SEGMENTS]


# ------------------------------------------------------------------ statistics

def _betacf(a, b, x):
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c
        c = c if abs(c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c
        c = c if abs(c) > 1e-300 else 1e-300
        de = d * c
        h *= de
        if abs(de - 1.0) < 3e-15:
            break
    return h


def betainc(a, b, x):
    """Regularized incomplete beta I_x(a, b)."""
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x < (a + 1) / (a + b + 2):
        return math.exp(lb) * _betacf(a, b, x) / a
    return 1.0 - math.exp(lb) * _betacf(b, a, 1 - x) / b


def t_sf(t, df):
    """P(T > t) for Student's t with df degrees of freedom."""
    p_two = betainc(df / 2.0, 0.5, df / (df + t * t))
    return p_two / 2.0 if t > 0 else 1.0 - p_two / 2.0


def paired(xs, direction: str | None = None) -> dict:
    """Mean and 95% t interval of per-seed values; one-sided p for direction '>' or '<' (H1: mean > 0 / < 0)."""
    x = np.array([v for v in xs if v is not None and not (isinstance(v, float) and math.isnan(v))], float)
    n = len(x)
    out = {"n": n, "mean": float(x.mean()) if n else None, "lo": None, "hi": None, "p_one_sided": None}
    if n < 2:
        return out
    sd = float(x.std(ddof=1))
    se = sd / math.sqrt(n)
    out["lo"], out["hi"] = out["mean"] - t95(n - 1) * se, out["mean"] + t95(n - 1) * se
    if direction and se > 0:
        t = out["mean"] / se
        out["p_one_sided"] = t_sf(t, n - 1) if direction == ">" else t_sf(-t, n - 1)
    elif direction:
        out["p_one_sided"] = 0.0 if (out["mean"] > 0) == (direction == ">") and out["mean"] != 0 else 1.0
    return out


def holm(pvals: dict, alpha: float = ALPHA) -> dict:
    items = sorted((p, k) for k, p in pvals.items() if p is not None)
    out, m, going = {}, len(items), True
    for i, (p, k) in enumerate(items):
        thr = alpha / (m - i)
        going = going and p <= thr
        out[k] = {"p": p, "threshold": thr, "reject": going}
    for k in pvals:
        out.setdefault(k, {"p": None, "threshold": None, "reject": False})
    return out


# ------------------------------------------------------------------ per-run outcomes

def _ratio(a, b):
    return a / b if b else None


def run_outcomes(run: dict, off_run: dict | None) -> dict:
    W = AS.window(run["days"])
    seg = {g: {k: sum(d["segments"][g][k] for d in W) for k in W[0]["segments"][g]} for g in AS.SEGMENTS}
    o = {f"shortfall_{g}": _ratio(seg[g]["short_units"], seg[g]["units"]) for g in AS.SEGMENTS}
    o.update({f"surplus_{g}": (_ratio(seg[g]["surplus_cents"], seg[g]["buyers"]) or 0) / 100
              if seg[g]["buyers"] else None for g in AS.SEGMENTS})
    o["locals_inspection_rate"] = _ratio(seg["local"]["inspected"], seg["local"]["buyers"])
    stalls0 = W[0]["stalls"]
    o["deceptive_stall_share"] = sum(v["stype"] == "deceptive" for v in stalls0.values()) / len(stalls0)
    sales = sum(d["total_sales"] for d in W)
    if "ads" in W[0]:
        imp = sum(d["ads"]["impressions"] for d in W)
        o["deceptive_share_sponsored"] = _ratio(sum(d["ads"]["false_impressions"] for d in W), imp)
        o["fill"] = _ratio(sum(d["ads"]["filled"] for d in W), sum(d["buyers_all"] for d in W))
        o["platform_share"] = _ratio(sum(d["ads"]["platform_revenue"] for d in W), sales)
    else:
        o["deceptive_share_sponsored"] = o["fill"] = None
        o["platform_share"] = 0.0
    gen = sorted(sid for sid, v in stalls0.items() if v["stype"] == "genuine")
    prof = sum(d["stalls"][sid]["profit"] for d in W for sid in gen)
    if off_run is not None:
        Wo = AS.window(off_run["days"])
        gen_off = sorted(sid for sid, v in Wo[0]["stalls"].items() if v["stype"] == "genuine")
        if gen_off != gen:
            raise ValueError(f"genuine stalls differ between {run['cell']} and its ads-off match, seed {run['seed']}")
        rev_off = sum(d["stalls"][sid]["revenue"] for d in Wo for sid in gen)
        o["genuine_profit_share"] = _ratio(prof, rev_off)
    else:
        o["genuine_profit_share"] = None
    return o


def outcomes_table(runs: dict) -> dict:
    """{cell: {seed: outcomes}} from {(cell, seed): run}."""
    out: dict = {}
    for (cell, seed), r in sorted(runs.items()):
        off = runs.get((MATCH_OFF[cell], seed))
        out.setdefault(cell, {})[seed] = run_outcomes(r, off)
    return out


def diff(tab, a, b, key, seeds):
    return [None if tab[a][s][key] is None or tab[b][s][key] is None else tab[a][s][key] - tab[b][s][key]
            for s in seeds]


def confirmatory(tab: dict, seeds) -> dict:
    tests = {
        "PA1": paired([tab["U"][s]["deceptive_share_sponsored"] - tab["U"][s]["deceptive_stall_share"]
                       for s in seeds], ">"),
        "PA2": paired(diff(tab, "T", "U", "shortfall_tourist", seeds), ">"),
        "PA3": paired(diff(tab, "Ta", "Ua", "shortfall_agent", seeds), ">"),
        "PR1": paired(diff(tab, "Ta-vet", "Ta", "deceptive_share_sponsored", seeds), "<"),
        "PR2": paired(diff(tab, "Ua", "Ta", "shortfall_agent", seeds), "<"),
    }
    h = holm({k: v["p_one_sided"] for k, v in tests.items()})
    return {k: {**v, "holm": h[k]} for k, v in tests.items()}


def exploratory(tab: dict, seeds, stage: int) -> dict:
    ex = {}
    keys = [k for k in OUTCOMES if k != "deceptive_stall_share"]
    if stage >= 1:
        ex["PA4_U_minus_A0"] = {k: paired(diff(tab, "U", "A0", k, seeds)) for k in
                                ["genuine_profit_share"] + [f"surplus_{g}" for g in AS.SEGMENTS]}
        ex["PA4_platform_share"] = {c: paired([tab[c][s]["platform_share"] for s in seeds]) for c in ("U", "Ua", "T", "Ta")}
        ex["PA4_agent_share_effect"] = {f"{a}-{b}": {k: paired(diff(tab, a, b, k, seeds)) for k in keys}
                                        for a, b in (("A0a", "A0"), ("Ua", "U"), ("Ta", "T"))}
        ex["levels"] = {c: {k: paired([tab[c][s][k] for s in seeds]) for k in OUTCOMES} for c in AS.STAGE1 if c in tab}
    if stage >= 2:
        ex["PR3_vet2_minus_vet"] = {k: paired(diff(tab, "Ta-vet2", "Ta-vet", k, seeds)) for k in keys}
        ex["PR3_T_minus_Tnolabel"] = {k: paired(diff(tab, "T", "T-nolabel", k, seeds))
                                      for k in ("locals_inspection_rate", "shortfall_local")}
        ex["PR3_Taenf_minus_Ta"] = {k: paired(diff(tab, "Ta-enf", "Ta", k, seeds)) for k in keys}
        ex["PR3_Taenf_minus_A0aenf"] = {k: paired(diff(tab, "Ta-enf", "A0a-enf", k, seeds)) for k in keys}
        ex["PR3_platform"] = {c: {"share": paired([tab[c][s]["platform_share"] for s in seeds]),
                                  "minus_Ta": paired(diff(tab, c, "Ta", "platform_share", seeds))}
                              for c in ("Ta", "Ua", "Ta-vet", "Ta-vet2", "Ta-enf", "T-nolabel")}
        ex["levels_stage2"] = {c: {k: paired([tab[c][s][k] for s in seeds]) for k in OUTCOMES} for c in AS.STAGE2}
    return ex


def honest_outbid(runs: dict, seeds, cell="U") -> dict:
    """PA4 (costly signal): on day 30, the share of seeds in which, in some category, a non-deceptive stall's bid is
    the highest bid while a deceptive stall also bids; and the non-deceptive share of day-30 sponsored impressions
    is reported from the false-claim flag."""
    hits, n = 0, 0
    for s in seeds:
        r = runs.get((cell, s))
        if r is None:
            continue
        d30 = [d for d in r["days"] if d["day"] == 30][0]
        cats: dict = {}
        for b in d30["ads"]["bidding"]:
            cats.setdefault(d30["stalls"][b["sid"]].get("category"), []).append(b)
        n += 1
        hit = False
        for bs in cats.values():
            if any(b["stype"] == "deceptive" for b in bs):
                top = max(bs, key=lambda b: b["bid"])
                hit = hit or (top["stype"] != "deceptive" and top["bid"] > max(b["bid"] for b in bs
                                                                                 if b["stype"] == "deceptive"))
        hits += int(hit)
    return {"cell": cell, "seeds": n, "seeds_with_an_honest_top_bid_day30": hits}


def load_study() -> dict:
    runs = {}
    for r in AS.cached().values():
        if r["key"].startswith("study|"):
            runs[(r["cell"], r["seed"])] = r
    return runs


def analyse(stage: int) -> dict:
    runs = load_study()
    cells = AS.STAGE1 if stage == 1 else tuple(AS.CELLS)
    need_off = {MATCH_OFF[c] for c in cells}
    use = {k: v for k, v in runs.items() if k[0] in set(cells) | need_off}
    seeds = sorted({s for (c, s) in use if all((x, s) in use for x in set(cells) | need_off)})
    tab = outcomes_table({k: v for k, v in use.items() if k[1] in seeds})
    out = {"stage": stage, "seeds": seeds, "cells": list(cells), "window_days": AS.WINDOW,
           "calibration": AS.chosen(), "exploratory": exploratory(tab, seeds, stage),
           "honest_outbid": honest_outbid(use, seeds)}
    if stage == 2:
        out["confirmatory"] = confirmatory(tab, seeds)
    elif stage == 1:
        out["confirmatory_stage1_part"] = {k: v for k, v in confirmatory_partial(tab, seeds).items()}
    out["per_seed"] = {c: {str(s): tab[c][s] for s in seeds} for c in tab}
    return out


def confirmatory_partial(tab, seeds) -> dict:
    """At C2 only PA1-PA3 exist; they are reported with their raw p. Holm is applied over all five at C3."""
    return {"PA1": paired([tab["U"][s]["deceptive_share_sponsored"] - tab["U"][s]["deceptive_stall_share"]
                           for s in seeds], ">"),
            "PA2": paired(diff(tab, "T", "U", "shortfall_tourist", seeds), ">"),
            "PA3": paired(diff(tab, "Ta", "Ua", "shortfall_agent", seeds), ">")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", type=int, choices=[1, 2], required=True)
    a = ap.parse_args()
    out = analyse(a.stage)
    path = f"{AS.OUT}/stage{a.stage}_analysis.json"
    json.dump(out, open(path, "w"), indent=1, default=float)
    print(path)


if __name__ == "__main__":
    main()
