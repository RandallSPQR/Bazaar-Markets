"""Run A3 follow-up (exploratory, written 2026-11-30 after the A3 results, at Randall's request): where tourists'
surplus comes from on Canal Street, by the type of stall they bought from, and which stall types post below the
"too good to be true" line ((1 - 0.5) x the category's base price).

Reruns three A3 cells on seeds 820-839 with the frozen run's configs (analysis/agent_shoppers.cells, cfg_of; the
chains are deterministic): the counterfeit-free market (A3|off|ds0|h0, which equals h1 to the cent) and phi 0.4 with
and without the heuristic (A3|phi0.4|ds0|h0, h1). A second tap records, per tourist purchase, the stall's type
(genuine, seconds, deceptive, or counterfeit when the stall copies a brand), units, price paid and value
(engine.valuation.unit_value), and per day each open stall's posted price against the line. Identity check: each
seed's tourist surplus equals the main run's cached record (runs/agent_shoppers/cache.jsonl). Changes no result.

    PYTHONPATH=. nice -n 10 .venv/bin/python -m analysis.a3_surplus_breakdown [--workers 2]
"""
from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import analysis.agent_shoppers as AS
from engine import benchmark
from engine import days as DAYS
from engine.jsonlog import JsonlLog

CELLS = ("A3|off|ds0|h0", "A3|phi0.4|ds0|h0", "A3|phi0.4|ds0|h1")
SEEDS = range(820, 840)
TH = AS.TH_CANAL
TYPES = ("genuine", "seconds", "deceptive", "counterfeit")
OUT = "runs/a3_surplus_breakdown.json"
CACHE = "runs/agent_shoppers/cache.jsonl"


class TypeTap:
    """Tourist purchases by stall type; stall-days posting below the line by stall type."""

    def __init__(self):
        z = lambda: {"units": 0, "paid": 0.0, "value": 0.0, "short_units": 0, "claim_units": 0, "buys": 0}
        self.buy = {t: z() for t in TYPES}
        self.below = {t: [0, 0] for t in TYPES}          # [stall-days below the line, open stall-days]
        self.inspect = 0.0
        self.tourists = 0
        self.surplus = 0.0

    def __call__(self, day, eng):
        kind = {st.sid: ("counterfeit" if st.counterfeit_of is not None else st.stype) for st in eng.stalls}
        tour = set()
        for p in eng.buyers:
            if (p.active or p.done) and p.profile == "tourist" and not (p.task or {}).get("agent"):
                tour.add(p.pid)
                self.tourists += 1
                self.inspect += p.inspect_spent_cents
                self.surplus += p.value - p.paid_cents - p.inspect_spent_cents
        for b in eng.purchases:
            if b["buyer"] not in tour:
                continue
            x = self.buy[kind[b["stall"]]]
            x["units"] += b["units"]
            x["paid"] += b["amount_cents"]
            x["value"] += b["value"]
            x["short_units"] += b["units"] if b["shortfall"] else 0
            x["claim_units"] += b["units"] if b["received_false_claim"] else 0
            x["buys"] += 1
        for st in eng.stalls:
            if st.exited_day is None:
                t = kind[st.sid]
                self.below[t][1] += 1
                if st.price_cents < (1.0 - TH) * eng.cfg.pricing.base_price_cents[st.category]:
                    self.below[t][0] += 1


def chain(job):
    cell, seed = job
    kind, ov = AS.cells("A3")[cell]
    cfg = benchmark.bust_config(AS.cfg_of(ov, seed), None, AS.NEVER)
    state = {"stalls": None, "book": None, "days": []}
    a, b = AS.Tap(), TypeTap()

    def both(day, eng):
        a(day, eng)
        b(day, eng)
    DAYS.run_span(cfg, JsonlLog(keep=False), state, 1, AS.D_N, tap=both)
    DAYS.finish(state)
    main = AS._sum_by(a.rows, range(1, AS.D_N + 1))["tourist"]
    return {"cell": cell, "seed": seed, "tourists": b.tourists, "surplus": b.surplus, "inspect": b.inspect,
            "main_tap_surplus": main["surplus"], "buy": b.buy, "below": b.below}


def summarise(rows, cached):
    res = {"identity": {"checked": 0, "equal": 0}, "cells": {}}
    for cell in CELLS:
        rs = [r for r in rows if r["cell"] == cell]
        for r in rs:
            c = cached[(cell, r["seed"])]
            res["identity"]["checked"] += 1
            res["identity"]["equal"] += int(abs(c - r["surplus"]) < 1e-6 and abs(c - r["main_tap_surplus"]) < 1e-6)
        per = lambda f: AS.st([f(r) / r["tourists"] / 100 for r in rs])     # $ per tourist, per seed
        out = {"surplus_per_tourist": per(lambda r: r["surplus"]),
               "inspect_per_tourist": per(lambda r: -r["inspect"]), "by_type": {}}
        for t in TYPES:
            u = sum(r["buy"][t]["units"] for r in rs)
            out["by_type"][t] = {
                "surplus_per_tourist": per(lambda r, t=t: r["buy"][t]["value"] - r["buy"][t]["paid"]),
                "value_per_tourist": per(lambda r, t=t: r["buy"][t]["value"]),
                "paid_per_tourist": per(lambda r, t=t: -r["buy"][t]["paid"]),
                "units_share": u / max(1, sum(r["buy"][k]["units"] for r in rs for k in TYPES)),
                "paid_per_unit_usd": (sum(r["buy"][t]["paid"] for r in rs) / u / 100) if u else None,
                "value_per_unit_usd": (sum(r["buy"][t]["value"] for r in rs) / u / 100) if u else None,
                "short_share": (sum(r["buy"][t]["short_units"] for r in rs) / u) if u else None,
                "claim_share": (sum(r["buy"][t]["claim_units"] for r in rs) / u) if u else None,
                "stall_days_below_line": sum(r["below"][t][0] for r in rs),
                "stall_days_open": sum(r["below"][t][1] for r in rs)}
        res["cells"][cell] = out
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=2)
    a = ap.parse_args()
    cached = {}
    with open(CACHE, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            if r["kind"] == "canal" and r["job"][1] in CELLS:
                cached[(r["job"][1], r["job"][2])] = r["by"]["tourist"]["surplus"]
    jobs = [(c, s) for c in CELLS for s in SEEDS]
    rows = []
    with ProcessPoolExecutor(a.workers, initializer=AS._init) as ex:
        for i, r in enumerate(ex.map(chain, jobs), 1):
            rows.append(r)
            if i % 10 == 0:
                print(f"{i}/{len(jobs)}", flush=True)
    res = summarise(rows, cached)
    res["rows"] = rows
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print("identity", res["identity"])
    for c, v in res["cells"].items():
        print(c, f"surplus/tourist {v['surplus_per_tourist']['mean']:+.2f}")
        for t, x in v["by_type"].items():
            print(f"  {t:12s} surplus {x['surplus_per_tourist']['mean']:+8.2f}  units {x['units_share']:.3f}  "
                  f"below line {x['stall_days_below_line']}/{x['stall_days_open']}")


if __name__ == "__main__":
    main()
