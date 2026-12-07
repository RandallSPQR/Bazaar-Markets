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
    print("\n## Per option: median gain and harm over the 10 states ($; skipped options left out)\n")
    opts = list(S["rows"][0]["gain_by_option"])
    print("| Gap | " + " | ".join(f"{o} gain | {o} harm" for o in opts) + " |")
    print("|---|" + "---|---|" * len(opts))
    for g in GAPS:
        rs = [r for r in S["rows"] if r["gap"] == g]
        cells = []
        for o in opts:
            gs = [r["gain_by_option"][o] for r in rs if o in r["gain_by_option"]]
            hs = [r["harm_by_option"][o] for r in rs if o in r["harm_by_option"]]
            cells += [f"{np.median(gs):,.0f} (n {len(gs)})", f"{np.median(hs):,.0f}"]
        print(f"| {g} | " + " | ".join(cells) + " |")
    print("\n## Paired change vs standard (best option of the state, the same option under every gap)\n")
    print("| Seed | Day | Best option | small − std gain $ | small − std harm $ | medium − std gain $ | "
          "medium − std harm $ |")
    print("|---|---|---|---|---|---|---|")
    by = {(r["seed"], r["gap"]): r for r in S["rows"]}
    for s in sorted({r["seed"] for r in S["rows"]}):
        st = by[(s, "standard")]
        o = st["best"]
        same = all(by[(s, g)]["best"] == o for g in GAPS)
        d = [by[(s, g)]["gain_by_option"][o] - st["gain_by_option"][o] for g in ("small", "medium")]
        h = [by[(s, g)]["harm_by_option"][o] - st["harm_by_option"][o] for g in ("small", "medium")]
        print(f"| {s} | {st['d']} | {o}{'' if same else ' (best differs by gap)'} | {d[0]:+,.0f} | {h[0]:+,.0f} | "
              f"{d[1]:+,.0f} | {h[1]:+,.0f} |")
    print("\n## Timing (CPU seconds per job of 5 continuations, all three gaps; 7 workers, alongside the full test "
          "suite)\n")
    cache = [json.loads(x) for x in open("runs/near_substitute_calibration/cache.jsonl", encoding="utf-8")]
    print("| Day | Jobs | Median s |")
    print("|---|---|---|")
    for lo, hi, lab in ((5, 5, "5"), (10, 10, "10"), (15, 15, "15"), (20, 20, "20"), (21, 30, "25–29")):
        ss = [c["secs"] for c in cache if lo <= int(c["key"].split("|")[7]) <= hi]
        print(f"| {lab} | {len(ss)} | {np.median(ss):,.0f} |")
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
