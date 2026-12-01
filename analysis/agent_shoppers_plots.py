"""Plots for the Stage 3 summaries (plan 2026-12-01; written after the results, post hoc). Hand-built SVG in the style
of analysis/aisles_plots.py. Reads runs/agent_share.json and runs/too_good.json; writes runs/agent_share_gain.svg and
runs/too_good_shortfall.svg. Changes no result.

    PYTHONPATH=. .venv/bin/python -m analysis.agent_shoppers_plots
"""
import json

from analysis.aisles_plots import ACC, BG, INK, INK2, INK3, RULE, SANS, _t

SHARES = [0.0, 0.2, 0.4, 0.6, 0.8, 1.0]
GRAY = "#666"


def _line(x1, y1, x2, y2, c=RULE, w=0.6, dash=""):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{c}" stroke-width="{w}"{d}/>'


def _write(path, W, H, aria, body):
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="{aria}">',
           f'<rect width="{W}" height="{H}" fill="{BG}"/>', *body, "</svg>"]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))
    print("written", path)


def a1(path="runs/agent_share.json", out="runs/agent_share_gain.svg"):
    d = json.load(open(path, encoding="utf-8"))
    c = [d["cells"][f"A1|s{s:g}|ds0"]["primary"] for s in SHARES]
    m, lo, hi = [x["mean"] for x in c], [x["lo"] for x in c], [x["hi"] for x in c]
    s_star = d["PS3"]["s_star_share_of_locals"]
    bs = json.load(open("runs/agent_share_followup.json", encoding="utf-8"))["bootstrap"]    # follow-up, D6
    r_lo, r_hi = bs["pct2_5"], bs["pct97_5"]
    W, H = 900, 560
    x0, x1, y0, y1 = 110, 840, 450, 120          # plot box: s 0..1 -> x0..x1; gain -1..+0.6 -> y0..y1
    g_lo, g_hi = -0.9, 0.55
    X = lambda s: x0 + (x1 - x0) * s
    Y = lambda g: y0 - (y0 - y1) * (g - g_lo) / (g_hi - g_lo)
    b = [_t(24, 36, "Without detection, a bust-out starts to pay once half to nearly all locals are agents", 19),
         _t(24, 58, "Run A1, reference market (tourist 0.4, local 0.3, expert 0.3), detect_scale 0: bust-out gain, "
                    "mean and 95% t interval over seeds 800–819 (n 20)", 13, INK2)]
    band = " ".join(f"{X(s):.1f},{Y(h):.1f}" for s, h in zip(SHARES, hi)) + " " + \
        " ".join(f"{X(s):.1f},{Y(lw):.1f}" for s, lw in zip(SHARES[::-1], lo[::-1]))
    b.append(f'<polygon points="{band}" fill="{GRAY}" fill-opacity="0.12" stroke="none"/>')
    b.append(_line(X(0), Y(0), X(1), Y(0), RULE, 0.8))
    b.append(f'<polyline points="{" ".join(f"{X(s):.1f},{Y(v):.1f}" for s, v in zip(SHARES, m))}" fill="none" '
             f'stroke="{GRAY}" stroke-width="1.8"/>')
    for s, v in zip(SHARES, m):
        b.append(f'<circle cx="{X(s):.1f}" cy="{Y(v):.1f}" r="2.5" fill="{GRAY}"/>')
    b.append(_t(X(0) + 8, Y(m[0]) + 18, f"{m[0]:+.2f}% [{lo[0]:+.2f}, {hi[0]:+.2f}]", 12, INK))
    b.append(_t(X(1) - 4, Y(m[-1]) - 30, f"{m[-1]:+.2f}% [{lo[-1]:+.2f}, {hi[-1]:+.2f}]", 12, INK, "end"))
    # s* and the guess
    b.append(_line(X(r_lo), Y(0), X(min(r_hi, 1.0)), Y(0), ACC, 2.2))
    b.append(f'<circle cx="{X(s_star):.1f}" cy="{Y(0):.1f}" r="4.5" fill="{ACC}"/>')
    b.append(_line(X(s_star), Y(0) - 6, X(s_star) - 60, Y(0) - 86))
    b.append(_t(X(s_star) - 64, Y(0) - 106, f"breaks even at s* = {s_star:.2f} of locals (95% bootstrap {r_lo:.2f}–{r_hi:.2f})", 12, INK, "end",
                style="italic"))
    b.append(_t(X(s_star) - 64, Y(0) - 90, f"= {0.4 + 0.3 * s_star:.2f} of all buyers not inspecting ({0.4 + 0.3 * r_lo:.2f}–{0.4 + 0.3 * r_hi:.2f})", 12, INK, "end",
                style="italic"))
    g = (2 / 3 - 0.4) / 0.3
    b.append(_line(X(g), Y(0) - 7, X(g), Y(0) + 7, INK2, 1.2))
    b.append(_line(X(g), Y(0) + 9, X(g), Y(0) + 48))
    b.append(_t(X(g), Y(0) + 62, "Randall's guess: two thirds of all", 11, INK2, "middle", style="italic"))
    b.append(_t(X(g), Y(0) + 76, f"buyers not inspecting (s = {g:.2f})", 11, INK2, "middle", style="italic"))
    # axes (range frame)
    b.append(_line(X(0), y0 + 14, X(1), y0 + 14, RULE, 0.6))
    for s in SHARES:
        b.append(_line(X(s), y0 + 14, X(s), y0 + 10, RULE, 0.6))
        b.append(_t(X(s), y0 + 30, f"{s:g}", 11, INK3, "middle", family=SANS))
    b.append(_t((x0 + x1) / 2, y0 + 52, "agent share s: share of locals who shop by ratings and never inspect", 12,
                INK2, "middle"))
    ylo, yhi = min(lo), max(hi)
    b.append(_line(x0 - 16, Y(ylo), x0 - 16, Y(yhi), RULE, 0.6))
    for t in (-0.8, -0.6, -0.4, -0.2, 0.0, 0.2, 0.4):
        if ylo - 1e-9 <= t <= yhi + 1e-9:
            b.append(_line(x0 - 16, Y(t), x0 - 12, Y(t), RULE, 0.6))
            b.append(_t(x0 - 22, Y(t) + 4, f"{t:+.1f}%" if t else "0", 11, INK3, "end", family=SANS))
    b.append(_t(24, 100, "gain, % of honest sales", 12, INK2))
    b.append(_t(24, H - 30, "With detection (detect_scale 1) every share loses 2.9–3.1% of sales (not shown). Gain: per "
                            "seed, Σ (best bust-out day's 30-day profit − never) ÷ Σ honest revenue, 3 stalls.",
                10, "#aaa", family=SANS))
    b.append(_t(24, H - 16, "Engine 1.3.2; analysis/agent_shoppers.py (frozen), runs/agent_share.json, runs/agent_share_followup.json; plot post hoc. Red bar: s* 95% seed bootstrap.",
                10, "#aaa", family=SANS))
    aria = (f"Run A1: at detect_scale 0 the bust-out gain rises from {m[0]:+.2f}% of sales with no agents to "
            f"{m[-1]:+.2f}% when every local is an agent, crossing zero at s* {s_star:.2f} of locals "
            f"({0.4 + 0.3 * s_star:.2f} of all buyers not inspecting); 95% bootstrap range {r_lo:.2f} to {r_hi:.2f} of locals.")
    _write(out, W, H, aria, b)


def a3(path="runs/too_good.json", out="runs/too_good_shortfall.svg"):
    d = json.load(open(path, encoding="utf-8"))
    phis = [0.4, 0.6, 1.0]
    W, H = 900, 520
    y0, y1 = 420, 130                            # share 0..0.75
    Y = lambda v: y0 - (y0 - y1) * v / 0.75
    b = [_t(24, 36, "\"Too good to be true\" stops tourists buying counterfeits priced below half, and nothing more", 19),
         _t(24, 58, "Run A3, Canal Street (tourists only): share of tourists' units bought below a claimed quality, "
                    "seeds 820–839 (n 20); 95% t narrower than the marks", 13, INK2)]
    for k, ds in enumerate((0, 1)):
        px = 150 + k * 380
        b.append(_t(px - 40, 104, f"detect_scale {ds}", 13, INK, weight="bold"))
        off = d["cells"][f"A3|off|ds{ds}|h0"]["tourist_below_claim"]["mean"]
        b.append(_line(px - 20, Y(off), px + 300, Y(off), RULE, 0.8, "4,3"))
        b.append(_t(px + 300, Y(off) - 5, f"no counterfeits {off:.2f}", 10, INK3, "end", family=SANS))
        for i, phi in enumerate(phis):
            x = px + 30 + i * 110
            v0 = d["cells"][f"A3|phi{phi:g}|ds{ds}|h0"]["tourist_below_claim"]["mean"]
            v1 = d["cells"][f"A3|phi{phi:g}|ds{ds}|h1"]["tourist_below_claim"]["mean"]
            b.append(_line(x, Y(v0), x, Y(v1), RULE, 1.0))
            b.append(f'<circle cx="{x:.1f}" cy="{Y(v0):.1f}" r="5" fill="{GRAY}"/>')
            b.append(f'<rect x="{x - 6:.1f}" y="{Y(v1) - 6:.1f}" width="12" height="12" fill="none" stroke="{ACC}" '
                     f'stroke-width="1.4" transform="rotate(45 {x:.1f} {Y(v1):.1f})"/>')
            b.append(_t(x + 14, Y(v0) + 4, f"{v0:.2f}", 11, INK))
            if abs(v1 - v0) > 0.02:
                b.append(_t(x + 14, Y(v1) + 4, f"{v1:.3f}", 11, ACC))
            b.append(_t(x, y0 + 24, f"φ {phi:g}", 12, INK2, "middle"))
        if k == 0:
            b.append(_t(px + 30 - 14, Y(0.706) + 4, "heuristic off", 11, GRAY, "end", style="italic"))
            b.append(_t(px + 30 - 14, Y(0.0166) + 4, "θ 0.5, all buyers", 11, ACC, "end", style="italic"))
    b.append(_line(60, Y(0), 60, Y(0.75), RULE, 0.6))
    for t in (0, 0.25, 0.5, 0.75):
        b.append(_line(60, Y(t), 64, Y(t), RULE, 0.6))
        b.append(_t(54, Y(t) + 4, f"{t:g}", 11, INK3, "end", family=SANS))
    b.append(_t(24, y0 + 54, "φ: counterfeit price as a share of the original's. With the heuristic a buyer drops any "
                             "stall posting below (1 − θ) × base price.", 12, INK2))
    b.append(_t(24, H - 30, "Where the two marks coincide only the gray value is labelled. Counterfeits enter on day 2; "
                            "days 1–30 pooled.", 10, "#aaa", family=SANS))
    b.append(_t(24, H - 16, "Engine 1.3.2; analysis/agent_shoppers.py (frozen), runs/too_good.json; plot post hoc.",
                10, "#aaa", family=SANS))
    aria = ("Run A3: at phi 0.4 the heuristic cuts tourists' below-claim share from about 0.71 to 0.02 (ds 0) and "
            "0.32 to 0.01 (ds 1); at phi 0.6 and 1.0 it changes almost nothing.")
    _write(out, W, H, aria, b)


if __name__ == "__main__":
    a1()
    a3()
