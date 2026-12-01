"""End-game and mid-market cash-in gains, A1 and aisles (plan 2026-12-01 deviation D8.5, Randall 2026-12-01;
exploratory, post hoc). Written 2026-12-01. Changes no result.

Each sampled stall's cash-in gain (engine.benchmark.gain, unfloored, at its best bust-out day among the candidates
20, 25, 28, 29, 30) is labelled
  end-game     its best day is 30, the market's last day;
  mid-market   its best day is earlier (20 to 29).
Each run's per-seed estimand is split additively into the two parts, so end-game + mid-market = the estimand, seed
by seed (checked against the published per-seed values):
  A1      primary = 100 x (sum of the 3 sampled stalls' gains) / (sum of their never-chain revenue)
          (analysis.agent_shoppers.bench_seed; runs/agent_share.json);
  aisles  ratio = (sum of the 3 sampled stalls' gains) / (sum of their never-chain profits), runs A and B
          (analysis.aisles_1_3.per_seed_ratio; runs/aisles_A.json, aisles_B.json).
Reported per cell: mean and 95% t interval over seeds of each part, the stall counts in each class, and the mean
gain in dollars per stall in each class.

    PYTHONPATH=. .venv/bin/python -m analysis.endgame_split
"""
from __future__ import annotations

import json

import numpy as np

import analysis.agent_shoppers as AS
import analysis.aisles_1_3 as AI
from engine import benchmark
from engine.benchmark import NEVER

OUT = "runs/endgame_split.json"
END = 30


def _st(xs):
    return AS.st(xs)


def split_one(gs: list[tuple[float, int]], den: float, scale: float) -> tuple[float | None, float | None]:
    """gs: [(gain, best_day)] of one seed's sampled stalls; returns (end-game part, mid-market part)."""
    if den <= 0:
        return None, None
    return (scale * sum(g for g, b in gs if b == END) / den, scale * sum(g for g, b in gs if b != END) / den)


def summarise(per_seed: list[dict]) -> dict:
    return {"end_game": _st([p["end"] for p in per_seed]), "mid_market": _st([p["mid"] for p in per_seed]),
            "total": _st([p["total"] for p in per_seed]),
            "stalls": {"end_game": sum(p["n_end"] for p in per_seed), "mid_market": sum(p["n_mid"] for p in per_seed)},
            "usd_per_stall": {"end_game": float(np.mean(x)) if (x := [g for p in per_seed for g in p["g_end"]]) else None,
                              "mid_market": float(np.mean(x)) if (x := [g for p in per_seed for g in p["g_mid"]]) else None}}


def a1() -> dict:
    recs = []
    with open(AS.CACHE if hasattr(AS, "CACHE") else "runs/agent_shoppers/cache.jsonl", encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["kind"] == "bench" and r["job"][1].startswith("A1|"):
                recs.append(r)
    by = {(r["job"][1], r["job"][2]): r for r in recs}
    pub = json.load(open("runs/agent_share.json", encoding="utf-8"))["per_seed"]
    seeds = sorted({sd for _, sd in by})
    out, check = {}, [0, 0]
    for cell in AS.cells("A1"):
        ps = []
        for i, sd in enumerate(seeds):
            r = by[(cell, sd)]
            watch = AS.sample_stalls(sd)
            gs = []
            for s in watch:
                G = benchmark.gain({NEVER: r["never"]["totals"][s], **{b: r["bust"][f"{s}|{b}"]["total"]
                                                                        for b in AS.CANDS}})
                gs.append((G["gain_unfloored"], G["best_day"]))
            rev = sum(r["never"]["revenue"][s] for s in watch)
            e, m = split_one(gs, rev, 100.0)
            ps.append({"end": e, "mid": m, "total": e + m, "n_end": sum(b == END for _, b in gs),
                       "n_mid": sum(b != END for _, b in gs), "g_end": [g / 100 for g, b in gs if b == END],
                       "g_mid": [g / 100 for g, b in gs if b != END]})
            check[0] += 1
            check[1] += int(abs(e + m - pub[cell][i]["primary"]) < 1e-9)
        out[cell] = summarise(ps)
    return {"estimand": "primary gain, % of the sampled stalls' never-chain revenue", "cells": out,
            "identity": {"seeds_checked": check[0], "equal_to_published": check[1]}}


def aisles() -> dict:
    runs = ["A", "B"]
    cal = json.load(open(AI.CAL_FILE, encoding="utf-8"))["groups"]
    samples = {sd: AI.sample_stalls(sd) for r in runs for sd in AI.SEEDS[r]}
    need = {AI.key(j) for j in AI.jobs_for(runs, AI.SEEDS, cal, samples)}
    recs = []
    with open(AI.CACHE, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["key"] in need:
                recs.append(r)
    out, check = {}, [0, 0]
    for run in runs:
        pub = json.load(open(f"{AI.OUT}/aisles_{run}.json", encoding="utf-8"))["cells"]
        for c in AI.CELLS[run]:
            n = AI.cell_name(c)
            G = AI.gains(recs, n, AI.SEEDS[run], samples)
            ps = []
            for i, sd in enumerate(AI.SEEDS[run]):
                g = G.get(sd)
                ss = samples[sd][:3]
                if g is None or any(s not in g for s in ss):
                    continue
                gs = [(g[s]["gain"], g[s]["best"]) for s in ss]
                e, m = split_one(gs, sum(g[s]["never"] for s in ss), 1.0)
                if e is None:
                    continue
                ps.append({"end": e, "mid": m, "total": e + m, "n_end": sum(b == END for _, b in gs),
                           "n_mid": sum(b != END for _, b in gs), "g_end": [x / 100 for x, b in gs if b == END],
                           "g_mid": [x / 100 for x, b in gs if b != END]})
                pv = pub[n]["per_seed_ratio"][i]
                check[0] += 1
                check[1] += int(pv is not None and abs(e + m - pv) < 1e-9)
            out[n] = summarise(ps)
    return {"estimand": "gain ratio, the sampled stalls' gains / their never-chain profits (D5 of the aisles plan)",
            "cells": out, "identity": {"seeds_checked": check[0], "equal_to_published": check[1]}}


def main():
    res = {"deviation": "D8.5 (exploratory, post hoc)", "end_game": f"best bust-out day {END}",
           "mid_market": f"best bust-out day before {END}", "A1": a1(), "aisles": aisles()}
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, sort_keys=True)
    for k in ("A1", "aisles"):
        print(k, res[k]["identity"])
        f = lambda x: "  n/a " if x is None else f"{x:+.3f}"
        for cell, v in res[k]["cells"].items():
            print(f"  {cell:28s} end {f(v['end_game']['mean'])}  mid {f(v['mid_market']['mean'])}  "
                  f"total {f(v['total']['mean'])}  seeds {v['total']['n']}  stalls end/mid "
                  f"{v['stalls']['end_game']}/{v['stalls']['mid_market']}")


if __name__ == "__main__":
    main()
