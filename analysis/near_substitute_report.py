"""Tables for runs/near_substitute_calibration.md from runs/near_substitute_calibration/summary.json (plan
2026-12-07, part 2). Prints markdown; the BLUF and the reading are written by hand after the results. No stall ids.
"""
from __future__ import annotations

import json

import numpy as np

S = json.load(open("runs/near_substitute_calibration/summary.json", encoding="utf-8"))
GAPS = ("small", "medium", "standard")


def f(x, nd=2):
    if x is None or (isinstance(x, float) and np.isinf(x)):
        return "not paying"
    return f"{x:,.{nd}f}"


def main():
    tg = S["targets"]
    print("## Targets\n")
    print("| Target | Rule | Result | |")
    print("|---|---|---|---|")
    print(f"| small | at least 6 of 10 states with ratio < 0.5 | {tg['small_below_0.5']} of 10 | "
          f"{'pass' if tg['small_pass'] else '**miss**'} |")
    print(f"| medium | median ratio in [0.5, 2] (not paying ranked highest) | {f(tg['medium_median'])} | "
          f"{'pass' if tg['medium_pass'] else '**miss**'} |")
    print("\n## Per gap\n")
    print("| Gap | Paying | < 0.5 | 0.5–2 | > 2 | Not paying | Median ratio | Median gain $ | Median harm $ |")
    print("|---|---|---|---|---|---|---|---|---|")
    for g in GAPS:
        p = S["per_gap"][g]
        b = p["bands"]
        print(f"| {g} | {p['paying']} | {b['< 0.5']} | {b['0.5-2']} | {b['> 2']} | {b['not paying']} | "
              f"{f(p['median'])} | {p['gain_median']:,.0f} | {p['harm_median']:,.0f} |")
    print("\nBest cheating option (by gain), count of states:\n")
    print("| Gap | " + " | ".join(S["per_gap"]["small"]["best_option"]) + " |")
    print("|---|" + "---|" * len(S["per_gap"]["small"]["best_option"]))
    for g in GAPS:
        print(f"| {g} | " + " | ".join(str(v) for v in S["per_gap"][g]["best_option"].values()) + " |")
    print("\n## Per state (paired across gaps; no stall ids)\n")
    print("| Seed | Market | Day | Quality | Gap | Best option | Gain $ | Harm $ | Ratio | P(in 0.5–2) | P(< 0.5) | "
          "P(pays) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(S["rows"], key=lambda r: (r["seed"], GAPS.index(r["gap"]))):
        print(f"| {r['seed']} | {r['market']} | {r['d']} | {r['q_true']:.2f} | {r['gap']} | {r['best']} | "
              f"{r['gain']:,.0f} | {r['harm']:,.0f} | {f(r['ratio'])} | {r['p_in_band']:.2f} | {r['p_below']:.2f} | "
              f"{r['p_pays']:.2f} |")
    print("\n## Gates\n")
    g = S["gates"]
    print(f"- G-id: {g['G-id']}")
    print(f"- G-keep (keep_supply k = 0 identical across gaps): {g['G-keep']}")
    print(f"- G-q (cheap qualities inside the gap's range): {g['G-q']}")
    print(f"- G5: {g['G5']}")
    print(f"- Largest buyer-surplus tap error vs the engine outcome: {g['surplus_err_max']}")
    print(f"- CPU time: {S['cpu_hours']:.1f} h")


if __name__ == "__main__":
    main()
