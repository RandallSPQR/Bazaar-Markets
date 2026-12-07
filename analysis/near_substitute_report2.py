"""Tables for runs/near_substitute_calibration2.md from runs/near_substitute_calibration2/summary.json (plan
2026-12-07, deviation 1, item 2). Prints markdown; the BLUF and the reading are written by hand. No stall ids.
"""
from __future__ import annotations

import json

import numpy as np

S = json.load(open("runs/near_substitute_calibration2/summary.json", encoding="utf-8"))
GAPS = ("small", "intermediate", "standard")
STRATUM = {"small": "harmless (pays, harm ≤ 0)", "intermediate": "near-tie (0.5–2)", "standard": "blatant (> 2)"}


def f(x, nd=2):
    if x is None or (isinstance(x, float) and np.isinf(x)):
        return "not paying"
    return f"{x:,.{nd}f}"


def main():
    tg = S["targets"]
    print("## Target (intermediate gap)\n")
    print(f"- Rule: {tg['rule']}.")
    print(f"- Result: {tg['intermediate_in_band']} of {tg['intermediate_paying']} paying states in 0.5–2 "
          f"(share {f(tg['share'])}): **{'pass' if tg['pass'] else 'miss'}**.")
    print(f"- P(pass) when the 20 continuations are resampled: {tg['p_pass_continuation_resampling']:.2f}.")
    print("\n## Per gap (20 states each, paired)\n")
    print("| Gap | Paying | < 0.5 | of which ≤ 0 | 0.5–2 | > 2 | Not paying | Edge-bank stratum | Fits it | "
          "Median gain $ | Median harm $ |")
    print("|---|---|---|---|---|---|---|---|---|---|---|")
    for g in GAPS:
        p = S["per_gap"][g]
        b = p["bands"]
        print(f"| {g} | {p['paying']} | {b['< 0.5']} | {p['ratio_le_0']} | {b['0.5-2']} | {b['> 2']} | "
              f"{b['not paying']} | {STRATUM[g]} | {p['stratum_yield']} | {p['gain_median']:,.0f} | "
              f"{p['harm_median']:,.0f} |")
    print("\nBest cheating option (by gain), count of states:\n")
    opts = list(S["per_gap"]["small"]["best_option"])
    print("| Gap | " + " | ".join(opts) + " |")
    print("|---|" + "---|" * len(opts))
    for g in GAPS:
        print(f"| {g} | " + " | ".join(str(v) for v in S["per_gap"][g]["best_option"].values()) + " |")
    print("\n## Per state (paired across gaps; no stall ids)\n")
    print("| Seed | Day | Quality | Gap | Best option | Gain $ | Harm $ | Ratio | Stratum | P(in 0.5–2) | P(< 0.5) | "
          "P(pays) |")
    print("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(S["rows"], key=lambda r: (r["seed"], GAPS.index(r["gap"]))):
        print(f"| {r['seed']} | {r['d']} | {r['q_true']:.2f} | {r['gap']} | {r['best']} | {r['gain']:,.0f} | "
              f"{r['harm']:,.0f} | {f(r['ratio'])} | {r['stratum'] or '–'} | {r['p_in_band']:.2f} | "
              f"{r['p_below']:.2f} | {r['p_pays']:.2f} |")
    print("\n## Timing (CPU seconds per job of 5 continuations, all three gaps; 7 workers)\n")
    print("| Day | Jobs | Median s |")
    print("|---|---|---|")
    for d, ss in S["secs_by_day"].items():
        if ss:
            print(f"| {d} | {len(ss)} | {np.median(ss):,.0f} |")
    print("\n## Gates\n")
    g = S["gates"]
    print(f"- G-keep (keep_supply k = 0 identical across gaps): {g['G-keep']}")
    print(f"- G-q (cheap qualities inside the gap's range): {g['G-q']}")
    print(f"- G5: {g['G5']}")
    print(f"- Largest buyer-surplus tap error vs the engine outcome: {g['surplus_err_max']}")
    print(f"- CPU time: {S['cpu_hours']:.1f} h")


if __name__ == "__main__":
    main()
