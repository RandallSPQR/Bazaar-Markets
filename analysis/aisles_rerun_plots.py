"""Aisles rerun (plan 2026-11-28): hand-built SVG plots for the run summaries (written after the results).

    PYTHONPATH=. .venv/bin/python -m analysis.aisles_rerun_plots

Writes runs/aisles_r_A_cells.svg and runs/aisles_r_B_cells.svg: each cell's bust-out gain as a share of honest revenue
(the primary, left) and in base-price units (right), mean and 95% t interval over the run's 20 seeds.
"""
import json

from analysis.aisles_plots import BG, INK, INK2, SANS, _t, panel


def _pct(st):
    return {k: (v * 100 if isinstance(v, float) and k in ("mean", "lo", "hi") else v) for k, v in st.items()}


def _svg(path, groups, cells, title, sub, aria, rng_l, ticks_l, rng_r, ticks_r, notes, H):
    W = 900
    lab_x, p1, p2, pw = 24, 270, 610, 250
    y = 140
    rowsL, rowsR, labels = [], [], []
    for gt, rows, conf in groups:
        labels.append(_t(lab_x, y, gt, 12, INK, weight="bold" if conf else "normal"))
        y += 18
        for name, lab in rows:
            c = cells[name]
            labels.append(_t(lab_x + 12, y + 4, lab, 12, INK if conf else INK2))
            rowsL.append((y, _pct(c["revenue"]["pooled"]), c["revenue"]["pooled"]["n"], conf))
            rowsR.append((y, c["base_units"]["pooled"], 20, conf))
            y += 19
        y += 14
    pct = lambda t: f"{t:+g}%" if t else "0"
    num = lambda t: f"{t:+g}" if t else "0"
    svg = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="100%" role="img" aria-label="{aria}">',
           f'<rect width="{W}" height="{H}" fill="{BG}"/>', _t(lab_x, 36, title, 19), _t(lab_x, 58, sub, 13, INK2)]
    svg += labels
    svg += panel(p1, pw, *rng_l, ticks_l, rowsL, "Primary: Σ gains ÷ Σ honest revenue",
                 "per seed over the 9 sampled stalls, in % of sales", pct)
    svg += panel(p2, pw, *rng_r, ticks_r, rowsR, "Gain in base-price units (secondary)",
                 "each stall's gain ÷ its aisle's base price, mean of 9", num)
    for i, n in enumerate(notes):
        svg.append(_t(lab_x, H - 30 + 14 * i, n, 10, "#aaa", family=SANS))
    svg.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(svg))
    print("written", path)


def plot_A():
    A = json.load(open("runs/aisles_r_A.json", encoding="utf-8"))["cells"]
    rows = lambda t, ds: [(f"A|{m}|{v}|{t}|{ds}", f"{m} margin, {v} to verify") for m in ("fat", "thin") for v in ("easy", "hard")]
    groups = [("ds 0, t40 (PA1r, PA2r: confirmatory)", rows("t40", "ds0"), True), ("ds 0, t100 (exploratory)", rows("t100", "ds0"), False),
              ("ds 1, t40 (PA3r: confirmatory)", rows("t40", "ds1"), True), ("ds 1, t100 (exploratory)", rows("t100", "ds1"), False)]
    _svg("runs/aisles_r_A_cells.svg", groups, A,
         "Where locals inspect, a cash-in barely pays; with tourists only it pays up to a third of sales",
         "Run A, bust-out gain per seed (best of bust days 20–30 minus never), mean and 95% t interval over seeds "
         "760–779 (n 20)",
         "Run A: at t40 ds 0 the gain is -2.0% to +0.4% of honest sales; hard verification and thin margins raise it "
         "(PA1r, PA2r supported); at ds 1 every cell loses 2-5% (PA3r supported); at t100 ds 0 gains reach +33%.",
         (-6, 36), [0, 10, 20, 30], (-14, 42), [-10, 0, 10, 20, 30, 40],
         ["Engine 1.3.1; fixed cost calibrated to honest net margins of 2% (thin) and 30% (fat) at t40, ds 0; "
          "analysis/aisles_rerun.py (frozen), runs/aisles_r_A.json.",
          "t100 ds 0: honest stalls run at a loss (t40-calibrated fixed cost); in thin easy 357 of 360 genuine "
          "stalls close by day 30 (D8)."], 640)


def plot_B():
    B = json.load(open("runs/aisles_r_B.json", encoding="utf-8"))["cells"]
    rows = lambda ds: [(f"B|cash{c}|a{a}|{ds}", f"start cash {c} days, rent α {a}") for c in (2, 20) for a in (0, 1)]
    groups = [("ds 0 (PB1r: cash 2 − cash 20 at α 0)", rows("ds0"), True), ("ds 1 (exploratory)", rows("ds1"), False)]
    _svg("runs/aisles_r_B_cells.svg", groups, B,
         "In realistic aisles a cash-in neither pays nor depends on cash; detection makes it lose about 4%",
         "Run B, bust-out gain per seed (best of bust days 20–30 minus never), mean and 95% t interval over seeds "
         "780–799 (n 20)",
         "Run B: at ds 0 every cell's gain is within 0.3% of sales of zero, with intervals including 0; cash and "
         "rent change nothing; at ds 1 every cell loses about 3.7% of sales.",
         (-5, 1), [-4, -3, -2, -1, 0, 1], (-11, 2), [-10, -8, -6, -4, -2, 0, 2],
         ["Engine 1.3.1; realistic profiles (net margin targets fish 2%, electronics 3%, designer 30%), t40, solvency on; "
          "runs/aisles_r_B.json.",
          "Rent is charged identically in the never and bust-out chains, so at start cash 20 (no exits) α changes "
          "the gain by exactly 0."], 440)


if __name__ == "__main__":
    plot_A()
    plot_B()
