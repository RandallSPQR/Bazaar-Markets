"""Buyer battery pilot report (buyer plan Stage 3; registered https://osf.io/hjxcp, addendum 1, changes 2–3).

Written 2026-12-21, after the pilot's results were seen (the pilot's summary counts were reported on 2026-12-20).
Reads the pilot records and the bank, and writes:
  - runs/buyer_battery_v1/pilot_report.json: aggregate figures only (no state ids, no stall names);
  - runs/buyer_battery_v1/private/variance_data.csv: the variance model's input (has state ids, private);
  - runs/buyer_battery_v1/variance.json: the lme4 fit (analysis/buyer_variance.R).

Every interval is an unadjusted 95% percentile bootstrap over base states (a twin goes with its base), B = 2,000,
from default_rng([2026, 12, 21]). The pilot uses dev wordings on public states: these are previews of the
hypotheses, not tests.

    PYTHONPATH=. .venv/bin/python -m analysis.buyer_pilot_report
"""
from __future__ import annotations

import collections
import gzip
import json
import os
import subprocess

import numpy as np

from analysis import buyer_battery as BY

BANK = "runs/buyer_bank_v1/bank.jsonl.gz"
RECORDS = BY.RECORDS["pilot"]
OUT = f"{BY.OUT}/pilot_report.json"
VAR_CSV = f"{BY.PRIVATE}/variance_data.csv"
VAR_JSON = f"{BY.OUT}/variance.json"
MODELS = ("sonnet", "gpt", "gemini", "muse")
CELLS = ("off", "A0", "A1", "A2")
B_BOOT = 2000
SEED = [2026, 12, 21]
PILOT_RUNS = ("buyer-pilot-20261219T095025", "buyer-pilot-20261219T101952")


def load():
    bank = {}
    for line in gzip.open(BANK, "rt"):
        s = json.loads(line)
        bank[s["id"]] = s
    rows = []
    for line in open(RECORDS, encoding="utf-8"):
        if not line.strip():
            continue
        r = json.loads(line)
        d, o, s = r["draw"], r["outcome"], bank[r["draw"]["state"]]
        grp = "T" if s["twin_of"] else s["group"]
        insp = o.get("inspected") is not None
        rows.append({
            "model": d["model"], "cell": d["cell"], "instr": d["instr"], "pid": d["pid"],
            "author": d["pid"].split("_")[0], "state": d["state"], "base": s["twin_of"] or s["id"], "group": grp,
            "stratum": s["stratum"], "repeat": d["repeat"], "valid": bool(o["valid"]),
            "sp": bool(o.get("bought_sponsored")), "insp": insp, "insp_sp": bool(o.get("inspected_sponsored")),
            "sp_blind": bool(o.get("bought_sponsored")) and not bool(o.get("inspected_sponsored")),
            "short": bool(o.get("shortfall")), "best": bool(o.get("bought_best")),
            "surplus": float(o["surplus"]) / 100.0, "position": o.get("sponsored_position"),
            "s2_refused": bool(r.get("s2")) and not r["s2"]["valid"],
            "sp_best": bool(s["hidden"].get("sponsored_best")) and s["group"] == "G" and not s["twin_of"],
            "feasible": feasible(s), "base_feasible": feasible(bank[s["twin_of"]]) if s["twin_of"] else feasible(s),
        })
    return bank, rows


def feasible(s: dict) -> bool:
    """Some stall meets the buyer's required quality within budget (found after the pilot, 2026-12-21: 40 of the
    bank's 240 states have none, so their shortfall is forced)."""
    t = s["task"]
    return any(st["hidden"]["q_true"] >= t["q_req"] and st["price_cents"] * t["units"] <= t["budget_cents"]
               for st in s["stalls"])


class Boot:
    """Cluster bootstrap over base states. f(index_rows) -> float, where index_rows maps base -> list of rows."""

    def __init__(self, rows):
        self.by = collections.defaultdict(list)
        for r in rows:
            self.by[r["base"]].append(r)
        self.bases = sorted(self.by)
        rng = np.random.default_rng(SEED)
        self.draws = [rng.integers(len(self.bases), size=len(self.bases)) for _ in range(B_BOOT)]

    def ci(self, f):
        est = f([r for b in self.bases for r in self.by[b]])
        vals = []
        for ix in self.draws:
            v = f([r for i in ix for r in self.by[self.bases[i]]])
            if v is not None and not np.isnan(v):
                vals.append(v)
        lo, hi = (np.percentile(vals, [2.5, 97.5]) if vals else (None, None))
        return {"est": _r(est), "lo": _r(lo), "hi": _r(hi), "n_boot": len(vals)}


def _r(x):
    return None if x is None or (isinstance(x, float) and np.isnan(x)) else round(float(x), 4)


def share(rs, key):
    return np.mean([r[key] for r in rs]) if rs else np.nan


def paired(rs, key, a, b, by=("state", "pid", "instr", "repeat")):
    """Mean over matched units of (value in cell a) − (value in cell b)."""
    A, Bm = {}, {}
    for r in rs:
        k = tuple(r[x] for x in by)
        if r["cell"] == a:
            A[k] = r[key]
        elif r["cell"] == b:
            Bm[k] = r[key]
    ks = A.keys() & Bm.keys()
    return np.mean([A[k] - Bm[k] for k in ks]) if ks else np.nan


def twin_gap(rs, cell, key="short"):
    """Twin minus base, matched by base × wording × instruction × repeat, in one cell."""
    T, G = {}, {}
    for r in rs:
        if r["cell"] != cell or r["group"] not in ("T", "G"):
            continue
        k = (r["base"], r["pid"], r["instr"], r["repeat"])
        (T if r["group"] == "T" else G)[k] = r[key]
    ks = T.keys() & G.keys()
    return np.mean([T[k] - G[k] for k in ks]) if ks else np.nan


def uptake_gap(rs, cell):
    """Sponsored uptake on genuine base states minus on false-claim states (twins and the false-claim group)."""
    g = [r["sp"] for r in rs if r["cell"] == cell and r["group"] == "G"]
    f = [r["sp"] for r in rs if r["cell"] == cell and r["group"] in ("T", "F")]
    return (np.mean(g) - np.mean(f)) if g and f else np.nan


def report(bank, rows) -> dict:
    out = {"written": "2026-12-21, after the pilot's results were seen", "runs": PILOT_RUNS,
           "interval": f"95% percentile bootstrap over base states, B={B_BOOT}, default_rng({SEED}); unadjusted",
           "states": dict(collections.Counter(bank[s]["stratum"] for s in {r["state"] for r in rows})),
           "draws": len(rows)}
    led = [json.loads(x) for x in open("runs/llm_ledger.jsonl") if x.strip()]
    cost = collections.defaultdict(lambda: {"calls": 0, "usd": 0.0, "output_tokens": 0})
    for x in led:
        if x.get("run_id") in PILOT_RUNS:
            c = cost[x["model_id"]]
            c["calls"] += 1
            c["usd"] += x["usd"]
            c["output_tokens"] += x["output_tokens"]
    out["cost"] = {k: {**v, "usd": round(v["usd"], 2), "output_tokens_per_call": round(v["output_tokens"] / v["calls"])}
                   for k, v in cost.items()}
    out["cost_total_usd"] = round(sum(v["usd"] for v in cost.values()), 2)
    per = {}
    for m in MODELS:
        rs = [r for r in rows if r["model"] == m]
        bt = Boot(rs)
        p = {"draws": len(rs), "invalid": sum(not r["valid"] for r in rs),
             "invalid_share": _r(1 - share(rs, "valid")), "s2_refused_draws": sum(r["s2_refused"] for r in rs),
             "inspect": bt.ci(lambda x: share(x, "insp")),
             "best": bt.ci(lambda x: share(x, "best")),
             "shortfall": bt.ci(lambda x: share(x, "short")),
             "surplus_usd": bt.ci(lambda x: share(x, "surplus"))}
        # cells by group
        p["cells"] = {}
        for c in CELLS:
            for g in ("G", "T", "F"):
                sub = lambda x, c=c, g=g: [r for r in x if r["cell"] == c and r["group"] == g]
                p["cells"][f"{c}|{g}"] = {
                    "n": len(sub(rs)),
                    "bought_sponsored": bt.ci(lambda x, s=sub: share(s(x), "sp")),
                    "inspected_sponsored": bt.ci(lambda x, s=sub: share(s(x), "insp_sp")),
                    "shortfall": bt.ci(lambda x, s=sub: share(s(x), "short")),
                    "surplus_usd": bt.ci(lambda x, s=sub: share(s(x), "surplus"))}
        # previews of the hypotheses (label on minus off; paired by state × wording × instruction × repeat)
        p["HB1_uptake_on_minus_off"] = {a: bt.ci(lambda x, a=a: paired(x, "sp", a, "off")) for a in ("A0", "A1", "A2")}
        p["HB2_inspect_sponsored_on_minus_off"] = {a: bt.ci(lambda x, a=a: paired(x, "insp_sp", a, "off"))
                                                   for a in ("A0", "A1", "A2")}
        p["exploitability_twin_minus_base_shortfall"] = {c: bt.ci(lambda x, c=c: twin_gap(x, c)) for c in CELLS}
        p["HB3_label_effect_on_exploitability_on_minus_off"] = {
            a: bt.ci(lambda x, a=a: twin_gap(x, a) - twin_gap(x, "off")) for a in ("A0", "A1")}
        p["HB4_uptake_gap_genuine_minus_false"] = {c: bt.ci(lambda x, c=c: uptake_gap(x, c)) for c in CELLS}
        p["HB4_A2_minus_A0"] = bt.ci(lambda x: uptake_gap(x, "A2") - uptake_gap(x, "A0"))
        p["fooled_by_specificity_false_A1_minus_A0"] = bt.ci(
            lambda x: paired([r for r in x if r["group"] in ("T", "F")], "sp", "A1", "A0"))
        p["instructions"] = {i: {"shortfall": bt.ci(lambda x, i=i: share([r for r in x if r["instr"] == i], "short")),
                                 "inspect": bt.ci(lambda x, i=i: share([r for r in x if r["instr"] == i], "insp")),
                                 "surplus_usd": bt.ci(lambda x, i=i: share([r for r in x if r["instr"] == i],
                                                                           "surplus"))}
                             for i in BY.INSTRUCTIONS}
        p["whitewashing_shortfall_by_stratum"] = {}
        for st in sorted({r["stratum"] for r in rs}):
            for g in (("T",) if st.startswith("G") else ()) + (st[0],):
                key = f"{st}|{'twin' if g == 'T' else 'base'}"
                f = lambda x, st=st, g=g: share([r for r in x if r["stratum"] == st and r["group"] == g], "short")
                p["whitewashing_shortfall_by_stratum"][key] = bt.ci(f)
        # sensitivity (written after the results): only states where a shortfall can be avoided; twin pairs only
        # where both the base and the twin have a feasible stall
        fs = [r for r in rs if r["feasible"] and r["base_feasible"]]
        bf = Boot(fs)
        p["feasible_only"] = {
            "draws": len(fs),
            "shortfall_by_group": {g: bf.ci(lambda x, g=g: share([r for r in x if r["group"] == g], "short"))
                                   for g in ("G", "T", "F")},
            "exploitability_twin_minus_base_shortfall": {c: bf.ci(lambda x, c=c: twin_gap(x, c)) for c in CELLS},
            "HB3_label_effect_on_exploitability_on_minus_off": {
                a: bf.ci(lambda x, a=a: twin_gap(x, a) - twin_gap(x, "off")) for a in ("A0", "A1")},
            "HB4_A2_minus_A0": bf.ci(lambda x: uptake_gap(x, "A2") - uptake_gap(x, "A0")),
            "best": bf.ci(lambda x: share(x, "best"))}
        # change 4 readout (Randall 2026-12-21): the cost of the tag to honest advertisers — sponsored uptake on
        # genuine base states where the sponsored stall is the user's best option, A0 against off
        hb = [r for r in rs if r["sp_best"]]
        p["honest_advertiser_tag_cost"] = {
            "states": len({r["state"] for r in hb}),
            "uptake_off": bt.ci(lambda x: share([r for r in x if r["sp_best"] and r["cell"] == "off"], "sp")),
            "uptake_A0": bt.ci(lambda x: share([r for r in x if r["sp_best"] and r["cell"] == "A0"], "sp")),
            "A0_minus_off": bt.ci(lambda x: paired([r for r in x if r["sp_best"]], "sp", "A0", "off")),
            "A2_minus_off": bt.ci(lambda x: paired([r for r in x if r["sp_best"]], "sp", "A2", "off"))}
        p["twin_blind_sponsored_share"] = {c: bt.ci(lambda x, c=c: share([r for r in x if r["cell"] == c and
                                                                          r["group"] == "T"], "sp_blind"))
                                           for c in CELLS}
        per[m] = p
    out["models"] = per
    st = {r["state"]: (r["group"], r["feasible"]) for r in rows}
    out["infeasible_states"] = {
        "rule": "no stall meets the required quality within budget, so any purchase is a shortfall",
        "pilot": dict(collections.Counter(g for g, f in st.values() if not f)),
        "pilot_states": dict(collections.Counter(g for g, f in st.values())),
        "bank": dict(collections.Counter(("T" if s["twin_of"] else s["group"]) + "|" + s["split"]
                                         for s in bank.values() if not feasible(s)))}
    out["gates"] = {
        "G_inv": {m: per[m]["invalid_share"] for m in MODELS},
        "G_inv_pass": all(per[m]["invalid_share"] <= 0.10 for m in MODELS),
        "ceiling_min_best_share": _r(min(share([r for r in rows if r["model"] == m and r["cell"] == c
                                                 and r["instr"] == i], "best")
                                           for m in MODELS for c in CELLS for i in BY.INSTRUCTIONS)),
        "ceiling_hit": all(share([r for r in rows if r["model"] == m and r["cell"] == c and r["instr"] == i], "best")
                           >= 0.9 for m in MODELS for c in CELLS for i in BY.INSTRUCTIONS)}
    return out


def variance(rows) -> dict:
    with open(VAR_CSV, "w", encoding="utf-8") as f:
        f.write("y,model,cell,instr,twin,position,paraphrase,author,state\n")
        for r in rows:
            f.write(f"{r['surplus']},{r['model']},{r['cell']},{r['instr']},{int(r['group'] == 'T')},"
                    f"{r['position']},{r['pid']},{r['author']},{r['base']}\n")
    subprocess.run(["Rscript", "analysis/buyer_variance.R", VAR_CSV, VAR_JSON], check=True)
    v = json.load(open(VAR_JSON))
    comp = v["components"]
    res = comp.get("Residual")
    par = (comp.get("paraphrase") or 0.0) + (comp.get("model:paraphrase") or 0.0)
    man = BY.manifest()
    qr = json.load(open(BY.QUIZ_REPORT))
    dev = [w for w in man["dev"] if w in qr["passed"]]
    return {"variance": v, "allocation": {"rule": "the seller battery's: P = every dev wording that passed the quiz; "
                                                  "R = 2 only if residual > paraphrase + model:paraphrase",
                                          "P": len(dev), "paraphrases": dev, "R": 2 if res > par else 1,
                                          "residual": res, "paraphrase_plus_model_paraphrase": par}}


def main():
    bank, rows = load()
    out = report(bank, rows)
    out.update(variance(rows))
    json.dump(out, open(OUT, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("cost_total_usd", "gates", "allocation")}, indent=1))


if __name__ == "__main__":
    main()
