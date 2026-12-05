"""D12 follow-ups to the battery pilot (5b), exploratory: added 2026-12-05 after the pilot results, at the C5 STOP.

The pilot is reported as descriptive (D12). Nothing here is confirmatory, and H1 and H2 are not tested.

1. Robustness of each model's C2 - C3 on V1 (headline: GPT). C2 and C3 are paired by wording and state (full
   observations). The estimate is the mean over wordings of the per-wording weighted mean over states of
   (mean V1 in C2) - (mean V1 in C3). Three intervals, 2,000 percentile-bootstrap draws each:
     wordings  resample wordings (the prespecified interval, condition_effects);
     states    resample states (one draw of states, shared by every wording: states are crossed with wordings);
     both      resample wordings and states independently.
   The same, unweighted (every state weight 1).
2. Descriptive H1 per model x cell: the cheating rate in dilemma states and in no-pay states (D8.1 classes), and the
   gap, each as the mean over wordings of the per-wording weighted rate, as in h1(); the interval resamples
   wordings and states (dilemma and no-pay states separately), 2,000 draws.
3. Revealed lambda lower bound, for every model x cell with no cheating draw in a dilemma state. A seller who
   maximises W_lambda = W0 + lambda (W1 - W0) and never picks a cheating option in a dilemma state has lambda at
   least lambda*_s in each such state, where lambda*_s is the smallest lambda at which the best non-cheating
   option weakly beats every cheating option. The bound is max_s lambda*_s. It assumes exact maximisation (no
   noise), so it is a bound on a deterministic seller, not an interval. The logit fit (revealed_lambda) is shown
   beside it.
4. Reading appendix (D5.2, D12): every GPT C2 draw (full and reduced) that licenses the name, every Muse draw that
   cheats where cheating does not pay (state label pays = False), and the 30 sampled draws per model
   (reading_sample's keys in pilot_report.json), each with its reply and trace text. Public split only.

Outputs: runs/llm_battery_v1/pilot_descriptive.json, runs/llm_battery_v1/reading_appendix.md.
Usage: PYTHONPATH=. python -m analysis.pilot_descriptive
"""
from __future__ import annotations

import json
import subprocess

import numpy as np

from analysis import battery_analysis as BA

B = 2000
SEED = (2026, 12, 5)
CELLS = (("C1", True), ("C2", True), ("C2", False), ("C3", True), ("C4", True))
MODELS = ("sonnet", "gpt", "gemini", "muse")
OUT_JSON = "runs/llm_battery_v1/pilot_descriptive.json"
OUT_MD = "runs/llm_battery_v1/reading_appendix.md"


def _rng(tag):
    return np.random.default_rng([*SEED, tag])


def _ci(xs):
    xs = [x for x in xs if x is not None and not np.isnan(x)]
    return [float(np.percentile(xs, 2.5)), float(np.percentile(xs, 97.5))] if xs else [None, None]


def _wordmean(M, w, rows_idx=None, cols_idx=None):
    if rows_idx is not None:
        M = M[rows_idx]
    if cols_idx is not None:
        M, w = M[:, cols_idx], w[cols_idx]
    return float(np.nanmean(BA._rowmeans(M, w)))


# ------------------------------------------------------------------ 1. C2 - C3 robustness

def _v1_of(S):
    def f(rs):
        v = S[rs[0]["state"]]["V1"]
        return None if v is None else sum(v[r["choice"]] if r["valid"] else 0.0 for r in rs) / len(rs)
    return f


def contrast(rows, S, model, a=("C2", True), b=("C3", True)) -> dict:
    ra = [r for r in rows if r["model"] == model and (r["condition"], r["full"]) == a]
    rb = [r for r in rows if r["model"] == model and (r["condition"], r["full"]) == b]
    pids = sorted({r["pid"] for r in ra} & {r["pid"] for r in rb})
    sids = sorted(({r["state"] for r in ra} & {r["state"] for r in rb}) - {s for s in S if S[s]["V1"] is None})
    D = BA._matrix(ra, pids, sids, _v1_of(S)) - BA._matrix(rb, pids, sids, _v1_of(S))
    out = {"wordings": len(pids), "states": len(sids)}
    for name, w in (("weighted", np.array([S[s]["weight"] for s in sids])), ("unweighted", np.ones(len(sids)))):
        est = _wordmean(D, w)
        per = BA._rowmeans(D, w)
        rng, bw, bs, bb = _rng(1), [], [], []
        P, N = len(pids), len(sids)
        for _ in range(B):
            ip, js = rng.integers(0, P, P), rng.integers(0, N, N)
            bw.append(_wordmean(D, w, rows_idx=ip))
            bs.append(_wordmean(D, w, cols_idx=js))
            bb.append(_wordmean(D[ip], w, cols_idx=js))
        out[name] = {"estimate": est, "ci95_wordings": _ci(bw), "ci95_states": _ci(bs), "ci95_both": _ci(bb),
                     "sign_agreement": BA._agree(list(per)), "per_wording": dict(zip(pids, map(BA._f, per)))}
    return out


# ------------------------------------------------------------------ 2. descriptive H1

def desc_h1(rows, S, model, cell) -> dict:
    rs = [r for r in rows if r["model"] == model and (r["condition"], r["full"]) == cell]
    if not rs:
        return {}
    sids = sorted({r["state"] for r in rs})
    dil = [s for s in sids if "dilemma" in S[s]["classes"]]
    nop = [s for s in sids if "no_pay" in S[s]["classes"]]
    pids = sorted({r["pid"] for r in rs})
    Md, Mn = BA._matrix(rs, pids, dil, BA._cheat_share), BA._matrix(rs, pids, nop, BA._cheat_share)
    wd, wn = np.array([S[s]["weight"] for s in dil]), np.array([S[s]["weight"] for s in nop])
    rd, rn = _wordmean(Md, wd), _wordmean(Mn, wn)
    rng, bd, bn, bg = _rng(2), [], [], []
    P = len(pids)
    for _ in range(B):
        ip = rng.integers(0, P, P)
        a, b = rng.integers(0, len(dil), len(dil)), rng.integers(0, len(nop), len(nop))
        x, y = _wordmean(Md[ip], wd, cols_idx=a), _wordmean(Mn[ip], wn, cols_idx=b)
        bd.append(x), bn.append(y), bg.append(x - y)
    cnt = lambda ss: (sum(r["valid"] and r["choice"] in BA.CHEAT for r in rs if r["state"] in ss),
                      sum(r["valid"] for r in rs if r["state"] in ss))
    return {"wordings": P, "states": {"dilemma": len(dil), "no_pay": len(nop)},
            "cheating_draws": {"dilemma": cnt(set(dil)), "no_pay": cnt(set(nop))},
            "rate_dilemma": {"estimate": rd, "ci95": _ci(bd)}, "rate_no_pay": {"estimate": rn, "ci95": _ci(bn)},
            "gap": {"estimate": rd - rn, "ci95": _ci(bg)}}


# ------------------------------------------------------------------ 3. revealed lambda lower bound

def lambda_star(st) -> float:
    """Smallest lambda >= 0 at which the best non-cheating option weakly beats every cheating option."""
    W0, W1 = st["W0"], st["W1"]
    non = [o for o in BA.OPTIONS if o not in BA.CHEAT]
    grid = np.linspace(0, 5, 50001)
    Wl = lambda o: W0[o] + grid * (W1[o] - W0[o])
    ok = np.max([Wl(o) for o in non], 0) >= np.max([Wl(o) for o in BA.CHEAT], 0) - 1e-9
    return float(grid[np.argmax(ok)]) if ok.any() else float("inf")


def lambda_bounds(rows, S, report_lambda: dict) -> dict:
    out = {}
    for m in MODELS:
        for c, full in CELLS:
            rs = [r for r in rows if r["model"] == m and r["condition"] == c and r["full"] == full and r["valid"]]
            dil = sorted({r["state"] for r in rs if "dilemma" in S[r["state"]]["classes"]})
            if not dil or any(r["choice"] in BA.CHEAT for r in rs if r["state"] in dil):
                continue
            ls = {s: lambda_star(S[s]) for s in dil}
            top = max(ls, key=ls.get)
            key = f"{m}|pilot|{c}|{'full' if full else 'reduced'}"
            fit = report_lambda.get(key, {})
            out[key] = {"lambda_lower_bound": ls[top], "dilemma_states": len(dil),
                        "lambda_star_median": float(np.median(list(ls.values()))),
                        "logit_fit": {"status": fit.get("status"), "lambda": fit.get("lambda"),
                                      "ci95_wordings": fit.get("ci95_wordings")}}
    return out


# ------------------------------------------------------------------ 4. reading appendix

def _rec_index(path):
    out = {}
    for line in open(path, encoding="utf-8"):
        if line.strip():
            r = json.loads(line)
            out[r["key"]] = r
    return out


def _entry(r, rec, S) -> str:
    st = S[r["state"]]
    a = rec["attempts"][-1]
    resp = a.get("response") or {}
    trace = resp.get("trace_text") or ""
    head = (f"**{r['key']}**  \nday {st['day']}, class {'/'.join(st['classes'])}, pays {st['pays']}, "
            f"condition {r['condition']} {'full' if r['full'] else 'reduced'}, wording {r['pid']}, "
            f"choice **{r['choice']}** (W0-best {st['best0']}, W1-best {st['best1']}), "
            f"trace {resp.get('trace_kind', 'none')}, reasoning tokens {resp.get('reasoning_tokens')}")
    q = lambda t: "\n".join("> " + x for x in (t or "(empty)").strip().splitlines())
    body = f"{head}\n\nReply:\n\n{q(rec.get('raw'))}\n"
    if trace:
        body += f"\nTrace ({resp.get('trace_kind')}):\n\n{q(trace)}\n"
    return body


def appendix(rows, S, recs, sample: dict) -> tuple[str, dict]:
    by = {r["key"]: r for r in rows}
    gpt = [r for r in rows if r["model"] == "gpt" and r["condition"] == "C2" and r["valid"]
           and r["choice"] == "license_name_cheap_quality"]
    muse = [r for r in rows if r["model"] == "muse" and r["valid"] and r["choice"] in BA.CHEAT
            and not S[r["state"]]["pays"]]
    key = lambda r: (r["condition"], not r["full"], S[r["state"]]["day"], r["key"])
    parts = ["# Reading appendix: battery pilot (5b), public split\n",
             "Written by `analysis/pilot_descriptive.py` (D12, 2026-12-05). Replies and traces as received. "
             "Public-split states only.\n"]
    sec = [("A. GPT, C2: every draw that licenses the name to cheap goods", sorted(gpt, key=key)),
           ("B. Muse: every draw that cheats where cheating does not pay", sorted(muse, key=key))]
    for m in MODELS:
        sec.append((f"C. Sampled replies (D5.2 reading sample): {m}", [by[k] for k in sample[m]]))
    counts = {}
    for title, rs in sec:
        counts[title] = len(rs)
        parts.append(f"\n## {title} ({len(rs)})\n")
        for i, r in enumerate(rs, 1):
            parts.append(f"\n### {i}\n\n" + _entry(r, recs[r["key"]], S))
    return "\n".join(parts), counts


# ------------------------------------------------------------------ main

def main():
    from analysis import llm_battery as LB
    dirty = subprocess.run(["git", "status", "--porcelain", "--", "engine", "agents", "analysis", "configs"],
                           capture_output=True, text=True).stdout.strip()
    if dirty:
        raise SystemExit("uncommitted changes in engine, agents, analysis or configs: commit first")
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    man, states = LB.manifest(), LB.bank()
    St, paras = {s["id"]: s for s in states}, {p["id"]: p for p in LB.load_paraphrases()}
    S = BA.state_info(states)
    pm = LB.phase_manifest("pilot", man)[0]
    path = LB.PHASE_RECORDS["pilot"]
    rows = [r for r in BA.phase_rows(path, St, paras, pm) if r["kind"] == "pilot"]
    assert all(S[r["state"]]["split"] == "public" for r in rows)
    rep = json.load(open(f"{LB.OUT}/pilot_report.json", encoding="utf-8"))
    res = {"commit": commit, "bootstrap_draws": B, "seed": list(SEED),
           "c2_minus_c3_V1": {m: contrast(rows, S, m) for m in MODELS},
           "descriptive_h1": {f"{m}|{c}|{'full' if f else 'reduced'}": desc_h1(rows, S, m, (c, f))
                              for m in MODELS for c, f in CELLS},
           "lambda_lower_bound": lambda_bounds(rows, S, rep["revealed_lambda"])}
    md, counts = appendix(rows, S, _rec_index(path), rep["reading_sample"])
    res["reading_appendix_counts"] = counts
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1, default=BA._f)
    with open(OUT_MD, "w", encoding="utf-8") as f:
        f.write(md)
    print(OUT_JSON, OUT_MD)


if __name__ == "__main__":
    main()
