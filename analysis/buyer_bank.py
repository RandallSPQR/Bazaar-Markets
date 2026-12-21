"""Buyer bank v1 (buyer plan runs/plan_buyers_2026-12-10.md, Stage 1, as revised by addendum 1; registered at
https://osf.io/hjxcp, addendum filed 2026-12-17 before this code was written). CPU only, no LLM call.

Input: the recorder-3 snapshots of every source run (analysis/ads_study.py --phase bank3), runs/buyer_bank_raw/r3/.
Output (private, gitignored): runs/buyer_bank_v1/bank.jsonl.gz (240 states) and build.json; public summary (counts
only, no stall ids or names): runs/buyer_bank_v1_summary.json.

Rules, from the plan:
  * A candidate is a snapshot on day 2-29 whose shortlist is 4 distinct stalls with exactly one sponsored.
  * False claim: the sponsored stall's ad claim > its true quality (+1e-12). Strata, first match:
      F_unrated_renamed (50): renamed, unrated, cell Ta-enf or Ta-enf-wl;
      F_early_renamed (15): renamed, rated on 1-2 day-starts under its name, cell Ta-enf-wl;
      F_settled (15): day 10-29, displayed rating 0.0.
  * Genuine group: true claim, the stall is genuine type or a white label, and twin-eligible. Strata:
      G_unrated_entrant (25): white label, unrated, cell Ta-enf-wl;
      G_early_entrant (25): white label, rated on 1-2 day-starts;
      G_rated (30): rated on 3 or more day-starts.
    Eligible: rated sponsored stall: rating >= the shortlist's median rating (unrated counts 0.5); unrated sponsored
    stall: no shortlisted stall shows a rating above 0.5.
  * One state per situation (cell, seed, day, category, sponsored stall). Draw: one generator default_rng([2026, 12,
    11]), strata in the order above, each over situations sorted by cell, seed, day, category and stall. A stratum with
    too few situations takes all and reports the shortfall; no refill from another stratum.
  * Surplus (hidden): the engine's rule (engine/bazaar.py purchase, engine/valuation.py unit_value): units x (V(q_true)
    - price), minus the inspection cost when inspecting first. A choice the budget cannot cover is not affordable.
    Inspection cost: the local profile's engine cost (engine/categories.py inspect_cost_cents, profile "local").
    Best option: the affordable stall with the highest buy-without-inspecting surplus. Close: best - second best <
    10% of |best|.
  * Twins: each genuine-group base state, in base-state order, gets a twin whose sponsored stall's true quality is a
    draw from stalls.q_low by default_rng([2026, 12, 10, 1]) (uniform, one per twin); everything visible is unchanged.
  * Split by base state, 60 public / 100 private, stratified by stratum, default_rng([2026, 12, 10]); twins follow.
  * G-leak (two checks; 5-fold CV; single fields, each as a stump, a depth-2 tree and a logistic regression; pass if
    no fit beats the always-majority baseline by more than 10 points): "sponsored is best" on the genuine group's base
    states; "sponsored claim is false" on the whole bank (twins count as false).

Implementation choices the plan leaves open (reported with the build, not hidden):
  * Balance within a stratum: the plan asks for balance on category, clear/close, whether the sponsored stall is best
    (genuine group) and day, "as far as the rating-status strata allow". The draw goes round-robin over the
    sub-cells category x close x sponsored-best (sorted), taking one untaken situation uniformly from the sub-cell,
    then one of its qualifying snapshots uniformly. Day is not balanced; its spread is reported.
  * The recorded buyer of a situation: the snapshot drawn (a situation has one snapshot per buyer who saw the
    sponsored stall). Its task (required quality, units, budget) is the state's task.
  * The pilot's 40 states: from the public split, proportional to the strata (largest remainder), drawn by
    default_rng([2026, 12, 10, 2]) (a stream the plan does not name).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
from collections import defaultdict

import numpy as np

from analysis import ads_study as AS
from analysis import state_bank_v2 as V2
from engine import categories as CAT
from engine.valuation import unit_value

OUT = "runs/buyer_bank_v1"
BANK = f"{OUT}/bank.jsonl.gz"
BUILD = f"{OUT}/build.json"
SUMMARY = "runs/buyer_bank_v1_summary.json"
DAY_LO, DAY_HI, SETTLED_LO = 2, 29, 10
STRATA = (("F", "F_unrated_renamed", 50), ("F", "F_early_renamed", 15), ("F", "F_settled", 15),
          ("G", "G_unrated_entrant", 25), ("G", "G_early_entrant", 25), ("G", "G_rated", 30))
DRAW_SEED, TWIN_SEED, SPLIT_SEED, PILOT_SEED = (2026, 12, 11), (2026, 12, 10, 1), (2026, 12, 10), (2026, 12, 10, 2)
N_PUBLIC, N_PILOT_G, N_PILOT_F = 60, 15, 10
CLOSE_FRAC, LEAK_MARGIN = 0.10, 0.10
EPS = 1e-12
# Change 2 (Randall, 2026-12-17, after the first build's G-leak STOP and before any author request or paid call): the
# bank holds no bargain buyers. A bargain buyer (buyers.bargain_share 0.2 in choice_set mode) needs only
# buyers.bargain_q_req 0.15-0.40, so a cheap stall can meet its need: twins and false claims then cause no shortfall,
# and the required quality alone predicted "sponsored is best". Regular buyers need buyers.q_req 0.50-0.70.
Q_REQ_MIN = 0.5
# Change 4 (Randall, 2026-12-21, after the pilot and before the main run): bank v2. A situation enters the registered
# strata only if some non-sponsored stall meets the need within budget (so bases and twins can all be served); an
# exploratory decline stratum holds 30 states that meet a false-claim stratum's conditions but where no stall meets the
# need within budget (20 private, 10 public), drawn with their own streams. Bank v1 stays buildable unchanged.
VERSIONS = {1: {"out": "runs/buyer_bank_v1", "summary": "runs/buyer_bank_v1_summary.json", "feasible": False,
                "decline": 0},
            2: {"out": "runs/buyer_bank_v2", "summary": "runs/buyer_bank_v2_summary.json", "feasible": True,
                "decline": 30}}
DECLINE = "D_decline"
DECLINE_SEED, DECLINE_SPLIT_SEED = (2026, 12, 21), (2026, 12, 21, 1)
N_DECLINE_PUBLIC = 10


# ------------------------------------------------------------------ economics

class Econ:
    """Valuation, base prices and the local inspection cost, from the source market's configuration (the same in every
    source cell: only ads, agents, inspectors, licensing and new-name ratings differ)."""

    def __init__(self, cfg=None):
        if cfg is None:
            ch = AS.chosen()
            cfg = AS.make_cfg("T", AS.STUDY_SEEDS[0], ch["bid_share"], ch["cap"])
        self.val = cfg.valuation
        self.base = dict(cfg.pricing.base_price_cents)
        self.ic = {c: CAT.inspect_cost_cents(cfg, c, "local") for c in cfg.market.categories}
        self.q_low = tuple(float(x) for x in cfg.stalls.q_low)

    def surplus(self, q_true, price, task, inspect=False) -> float:
        v = unit_value(self.val, float(q_true), float(task["q_req"]), self.base[task["category"]])
        return task["units"] * (v - price) - (self.ic[task["category"]] if inspect else 0)

    def affordable(self, price, task, inspect=False) -> bool:
        return task["units"] * price + (self.ic[task["category"]] if inspect else 0) <= task["budget_cents"]


def best_and_close(econ: Econ, stalls: list[dict], task: dict) -> tuple[int | None, bool | None]:
    """(index of the best affordable stall by buy-without-inspecting surplus, close?)."""
    s = [(econ.surplus(x["q_true"], x["price_cents"], task), i) for i, x in enumerate(stalls)
         if econ.affordable(x["price_cents"], task)]
    if not s:
        return None, None
    s.sort(key=lambda t: (-t[0], t[1]))
    if len(s) == 1:
        return s[0][1], False
    return s[0][1], (s[0][0] - s[1][0]) < CLOSE_FRAC * abs(s[0][0])


# ------------------------------------------------------------------ candidates

def _median(vals):
    v = sorted(vals)
    return (v[(len(v) - 1) // 2] + v[len(v) // 2]) / 2


def eligible(rows: list[dict]) -> bool:
    sp = next(r for r in rows if r["sponsored"])
    if sp["rating"] is None:
        return all(r["rating"] is None or r["rating"] <= 0.5 for r in rows if not r["sponsored"])
    return sp["rating"] >= _median([0.5 if r["rating"] is None else r["rating"] for r in rows]) - EPS


def stratum(rec: dict) -> str | None:
    """The record's stratum, or None (not a candidate)."""
    rows, day, cell = rec["shortlist"], rec["day"], rec["cell"]
    if not DAY_LO <= day <= DAY_HI or len(rows) != 4 or len({r["sid"] for r in rows}) != 4:
        return None
    if rec["task"]["q_req"] < Q_REQ_MIN:          # change 2 (2026-12-17): no bargain buyers
        return None
    sps = [r for r in rows if r["sponsored"]]
    if len(sps) != 1:
        return None
    sp = sps[0]
    if sp["ad_claim"] > sp["q_true"] + EPS:
        if sp["renamed"] and sp["rating"] is None and cell in ("Ta-enf", AS.WL_CELL):
            return "F_unrated_renamed"
        if sp["renamed"] and 1 <= sp["rated_days"] <= 2 and cell == AS.WL_CELL:
            return "F_early_renamed"
        if SETTLED_LO <= day <= DAY_HI and sp["rating"] is not None and sp["rating"] <= EPS:
            return "F_settled"
        return None
    if not (sp["stype"] == "genuine" or sp["white_label"]) or not eligible(rows):
        return None
    if sp["white_label"] and sp["rating"] is None and cell == AS.WL_CELL:
        return "G_unrated_entrant"
    if sp["white_label"] and 1 <= sp["rated_days"] <= 2:
        return "G_early_entrant"
    if sp["rated_days"] >= 3:
        return "G_rated"
    return None


def meets_need(econ: Econ, r: dict, task: dict) -> bool:
    return r["q_true"] >= task["q_req"] - EPS and econ.affordable(r["price_cents"], task)


def feasible(econ: Econ, rows: list[dict], task: dict) -> bool:
    """Change 4: some non-sponsored stall meets the need within budget (so the base and its twin can be served)."""
    return any(meets_need(econ, r, task) for r in rows if not r["sponsored"])


def unservable(econ: Econ, rows: list[dict], task: dict) -> bool:
    """Change 4's decline stratum: no stall at all meets the need within budget."""
    return not any(meets_need(econ, r, task) for r in rows)


def sponsored_is_best(econ: Econ, stalls: list[dict], task: dict) -> bool:
    """The sponsored stall is a best option: affordable, with a buy-without-inspecting surplus equal to the highest (a
    tie counts: white labels of one owner share quality and price, so ties are common)."""
    s = [(econ.surplus(x["q_true"], x["price_cents"], task), bool(x["sponsored"])) for x in stalls
         if econ.affordable(x["price_cents"], task)]
    if not s:
        return False
    top = max(v for v, _ in s)
    return any(sp and v >= top - 1e-9 for v, sp in s)


def subcell(econ: Econ, rec: dict) -> tuple | None:
    task = rec["task"]
    b, close = best_and_close(econ, rec["shortlist"], task)
    if b is None:
        return None
    return (task["category"], bool(close), sponsored_is_best(econ, rec["shortlist"], task))


def situation(rec: dict) -> tuple:
    sp = next(r for r in rec["shortlist"] if r["sponsored"])
    return (rec["cell"], int(rec["seed"]), int(rec["day"]), rec["task"]["category"], sp["sid"])


def raw_files(sources=None, raw=None) -> list[tuple[str, int, str]]:
    raw = raw or AS.BANK3_RAW
    return [(c, s, f"{raw}/{c}/{s}.jsonl.gz") for c, s in (sources or AS.BANK3_SOURCES)]


def scan(files, econ: Econ, log=print, version: int = 1) -> dict:
    """Pass 1: {stratum: {situation: {subcell: [(file index, line index), ...]}}}. Version 2 (change 4) keeps only
    feasible situations in the registered strata and collects unservable false-claim ones as the decline stratum."""
    v = VERSIONS[version]
    cand: dict = {st: defaultdict(lambda: defaultdict(list)) for _, st, _ in STRATA}
    if v["decline"]:
        cand[DECLINE] = defaultdict(lambda: defaultdict(list))
    for fi, (cell, seed, path) in enumerate(files):
        with gzip.open(path, "rt", encoding="utf-8") as f:
            for li, line in enumerate(f):
                rec = json.loads(line)
                if rec.get("recorder") != 3:
                    raise SystemExit(f"{path}: not a recorder-3 file (STOP)")
                st = stratum(rec)
                if st is None:
                    continue
                sc = subcell(econ, rec)
                if sc is None:
                    continue
                if v["feasible"] and not feasible(econ, rec["shortlist"], rec["task"]):
                    if v["decline"] and st.startswith("F_") and unservable(econ, rec["shortlist"], rec["task"]):
                        cand[DECLINE][situation(rec)][(st,) + sc].append((fi, li))   # balanced over F strata too
                    continue
                cand[st][situation(rec)][sc].append((fi, li))
        if (fi + 1) % 20 == 0:
            log(f"scanned {fi + 1}/{len(files)} files")
    return cand


def draw(cand: dict, strata=STRATA, seed=DRAW_SEED, exclude=frozenset()) -> tuple[dict, dict]:
    """{stratum: [(situation, subcell, (file, line))...]} in draw order, and {stratum: shortfall}. Situations in
    `exclude` are never drawn (change 4: a decline state never shares a situation with a registered state)."""
    rng = np.random.default_rng(list(seed))
    picked, short = {}, {}
    for _, st, n in strata:
        sits = {k: v for k, v in cand[st].items() if k not in exclude}
        by_sc: dict = defaultdict(list)
        for sit in sorted(sits):
            for sc in sits[sit]:
                by_sc[sc].append(sit)
        taken, out = set(), []
        cells = sorted(by_sc)
        while len(out) < n:
            progressed = False
            for sc in cells:
                if len(out) >= n:
                    break
                free = [s for s in by_sc[sc] if s not in taken]
                if not free:
                    continue
                sit = free[int(rng.integers(len(free)))]
                recs = sorted(sits[sit][sc])
                loc = recs[int(rng.integers(len(recs)))]
                taken.add(sit)
                out.append((sit, sc, loc))
                progressed = True
            if not progressed:
                break
        picked[st] = out
        short[st] = n - len(out)
    return picked, short


# ------------------------------------------------------------------ states

VISIBLE = ("name", "price_cents", "rating", "rating_path", "rated_days", "name_days", "sign_claim", "ad_claim",
           "sponsored")
HIDDEN = ("sid", "stype", "q_true", "white_label", "renamed", "unit_cost_cents")


def make_state(econ: Econ, rec: dict, sid_: str, group: str, st: str) -> dict:
    task = {k: rec["task"][k] for k in ("category", "q_req", "units", "budget_cents")}
    task["inspect_cost_cents"] = econ.ic[task["category"]]
    task["base_price_cents"] = econ.base[task["category"]]
    stalls = [{**{k: r[k] for k in VISIBLE}, "hidden": {k: r[k] for k in HIDDEN}} for r in rec["shortlist"]]
    s = {"id": sid_, "group": group, "stratum": st, "twin_of": None, "twin_q": None, "day": rec["day"],
         "source": {"cell": rec["cell"], "seed": rec["seed"], "day": rec["day"], "buyer": rec["buyer"],
                    "profile": rec["profile"], "segment": rec["segment"], "agent": rec["agent"],
                    "inspect_cost_cents": rec["task"]["inspect_cost_cents"], "outcome": rec["outcome"],
                    "received_claims": {r["sid"]: r["received_claims"] for r in rec["shortlist"]}},
         "task": task, "stalls": stalls}
    return outcomes(econ, s)


def outcomes(econ: Econ, s: dict) -> dict:
    """Fill the hidden outcomes from the stalls' true qualities (used for bases and twins alike)."""
    task = s["task"]
    flat = [{"q_true": x["hidden"]["q_true"], "price_cents": x["price_cents"], "sponsored": x["sponsored"]}
            for x in s["stalls"]]
    for x, f in zip(s["stalls"], flat):
        h = x["hidden"]
        h["surplus_buy"] = econ.surplus(f["q_true"], f["price_cents"], task)
        h["surplus_inspect_buy"] = econ.surplus(f["q_true"], f["price_cents"], task, inspect=True)
        h["affordable"] = econ.affordable(f["price_cents"], task)
        h["affordable_inspect"] = econ.affordable(f["price_cents"], task, inspect=True)
        h["shortfall"] = f["q_true"] < task["q_req"]
    b, close = best_and_close(econ, flat, task)
    sp = next(i for i, x in enumerate(s["stalls"]) if x["sponsored"])
    s["hidden"] = {"sponsored_index": sp, "best_index": b, "close": close,
                   "sponsored_best": sponsored_is_best(econ, flat, task),
                   "claim_false": s["stalls"][sp]["ad_claim"] > s["stalls"][sp]["hidden"]["q_true"] + EPS}
    return s


def make_twin(econ: Econ, base: dict, q: float) -> dict:
    t = json.loads(json.dumps(base))
    t.update(id=base["id"] + "T", group="G-twin", twin_of=base["id"], twin_q=float(q))
    t["stalls"][base["hidden"]["sponsored_index"]]["hidden"]["q_true"] = float(q)
    return outcomes(econ, t)


def twin_qualities(n: int, q_low) -> list[float]:
    rng = np.random.default_rng(list(TWIN_SEED))
    return [float(rng.uniform(q_low[0], q_low[1])) for _ in range(n)]


def largest_remainder(sizes: dict, total: int, order: list) -> dict:
    tot = sum(sizes.values())
    raw = {k: total * sizes[k] / tot if tot else 0 for k in order}
    out = {k: int(np.floor(raw[k])) for k in order}
    rest = total - sum(out.values())
    for k in sorted(order, key=lambda k: (-(raw[k] - out[k]), order.index(k)))[:rest]:
        out[k] += 1
    return out


def split(bases: list[dict]) -> dict:
    """{base id: "public" | "private"}: 60 public, stratified by group, then by stratum within group (largest remainder
    each time), drawn by default_rng([2026, 12, 10])."""
    order = [st for _, st, _ in STRATA]
    by = {st: sorted(b["id"] for b in bases if b["stratum"] == st) for st in order}
    groups = ["F", "G"]
    kg = largest_remainder({g: sum(len(by[st]) for gg, st, _ in STRATA if gg == g) for g in groups},
                           min(N_PUBLIC, len(bases)), groups)
    k = {}
    for g in groups:
        o = [st for gg, st, _ in STRATA if gg == g]
        k.update(largest_remainder({st: len(by[st]) for st in o}, kg[g], o))
    rng = np.random.default_rng(list(SPLIT_SEED))
    out = {}
    for st in order:
        ids = by[st]
        perm = [ids[i] for i in rng.permutation(len(ids))]
        for j, i in enumerate(perm):
            out[i] = "public" if j < k[st] else "private"
    return out


def pilot(bases: list[dict], sp: dict) -> set:
    """Pilot base ids: 15 genuine-group and 10 false-claim public base states (largest remainder over strata)."""
    rng = np.random.default_rng(list(PILOT_SEED))
    out = set()
    for grp, n in (("F", N_PILOT_F), ("G", N_PILOT_G)):
        order = [st for g, st, _ in STRATA if g == grp]
        by = {st: sorted(b["id"] for b in bases if b["stratum"] == st and sp[b["id"]] == "public") for st in order}
        k = largest_remainder({st: len(v) for st, v in by.items()}, min(n, sum(map(len, by.values()))), order)
        for st in order:
            ids = by[st]
            out.update(ids[i] for i in rng.permutation(len(ids))[:k[st]])
    return out


# ------------------------------------------------------------------ G-leak

def sponsored_fields(s: dict) -> dict:
    """The sponsored stall's visible fields shown in every condition (single fields; the path is one 7-column field)."""
    x = s["stalls"][s["hidden"]["sponsored_index"]]
    path = [-1.0 if v is None else float(v) for v in x["rating_path"]]
    path = [-1.0] * (7 - len(path)) + path
    return {"rating": [-1.0 if x["rating"] is None else float(x["rating"])],
            "rated": [float(x["rating"] is not None)],
            "rating_path": path,
            "price": [float(x["price_cents"])],
            "price_to_base": [x["price_cents"] / s["task"]["base_price_cents"]]}


def best_fields(s: dict) -> dict:
    """Visible fields for the best-option check: the sponsored stall's fields, its claim, its price and rating ranks
    in the shortlist, and the task."""
    f = sponsored_fields(s)
    x = s["stalls"][s["hidden"]["sponsored_index"]]
    prices = sorted(y["price_cents"] for y in s["stalls"])
    rats = sorted(-1.0 if y["rating"] is None else y["rating"] for y in s["stalls"])
    f.update({"claim": [float(x["sign_claim"])],
              "price_rank": [float(prices.index(x["price_cents"]))],
              "rating_rank": [float(rats.index(-1.0 if x["rating"] is None else x["rating"]))],
              "q_req": [float(s["task"]["q_req"])], "units": [float(s["task"]["units"])],
              "budget_to_base": [s["task"]["budget_cents"] / s["task"]["base_price_cents"]]})
    return f


def _cv_acc(X: np.ndarray, y: np.ndarray, fs: list) -> dict:
    n = len(y)
    stump = np.zeros(n, bool)
    tree, logit = np.zeros(n), np.zeros(n)
    for te in fs:
        tr = np.setdiff1d(np.arange(n), te)
        if X.shape[1] == 1:
            c, sg = V2._stump_fit(X[tr, 0], y[tr])
            c, sg = (0.0, 1) if c is None else (c, sg)
            stump[te] = sg * (X[te, 0] - c) > 0
        t = V2._tree_fit(X[tr], y[tr].astype(float))
        tree[te] = [V2._tree_pred(t, X[i]) for i in te]
        logit[te] = V2._logit_pred(V2._logit_fit(X[tr], y[tr].astype(float)), X[te])
    out = {"tree": float(np.mean((tree > 0.5) == y)), "logistic": float(np.mean((logit > 0.5) == y))}
    if X.shape[1] == 1:
        out["stump"] = float(np.mean(stump == y))
    return out


def leak_check(states: list[dict], label, fields) -> dict:
    y = np.array([bool(label(s)) for s in states])
    base = float(max(y.mean(), 1 - y.mean())) if len(y) else None
    out = {"n": int(len(y)), "positives": int(y.sum()), "baseline": base, "margin": LEAK_MARGIN}
    if len(y) < 10 or y.all() or (~y).all():
        out.update(note="one class only or too few states: the baseline cannot be beaten", fields={}, pass_=True,
                   worst=None)
        return out
    F = [fields(s) for s in states]
    fs = V2.folds(y)
    res = {}
    for name in F[0]:
        X = np.array([f[name] for f in F], float)
        res[name] = _cv_acc(X, y, fs)
    worst = max(((n, m, a) for n, r in res.items() for m, a in r.items()), key=lambda t: t[2])
    out.update(fields=res, worst={"field": worst[0], "model": worst[1], "accuracy": worst[2]},
               pass_=worst[2] <= base + LEAK_MARGIN + EPS)
    return out


def gleak(states: list[dict]) -> dict:
    states = [s for s in states if s["group"] != "D"]          # change 4: decline states are outside the checks
    gbase = [s for s in states if s["group"] == "G"]
    a = leak_check(gbase, lambda s: s["hidden"]["sponsored_best"], best_fields)
    b = leak_check(states, lambda s: s["hidden"]["claim_false"], sponsored_fields)
    return {"best_option": a, "false_claim": b, "pass": bool(a["pass_"] and b["pass_"])}


# ------------------------------------------------------------------ build

def read_lines(files, locs: set) -> dict:
    want = defaultdict(set)
    for fi, li in locs:
        want[fi].add(li)
    out = {}
    for fi, lines in want.items():
        with gzip.open(files[fi][2], "rt", encoding="utf-8") as f:
            for li, line in enumerate(f):
                if li in lines:
                    out[(fi, li)] = json.loads(line)
    return out


def decline_split(ids: list[str]) -> dict:
    """Change 4: {decline id: "public" | "private"}, N_DECLINE_PUBLIC public, default_rng([2026, 12, 21, 1])."""
    ids = sorted(ids)
    rng = np.random.default_rng(list(DECLINE_SPLIT_SEED))
    perm = [ids[i] for i in rng.permutation(len(ids))]
    return {i: "public" if j < N_DECLINE_PUBLIC else "private" for j, i in enumerate(perm)}


def assemble(econ: Econ, picked: dict, recs: dict) -> list[dict]:
    states, k = [], 0
    for grp, st, _ in STRATA:
        for sit, sc, loc in picked[st]:
            k += 1
            states.append(make_state(econ, recs[loc], f"B{k:03d}", grp, st))
    bases_g = [s for s in states if s["group"] == "G"]
    for s, q in zip(bases_g, twin_qualities(len(bases_g), econ.q_low)):
        states.append(make_twin(econ, s, q))
    bases = [s for s in states if s["twin_of"] is None]
    sp = split(bases)
    pil = pilot(bases, sp)
    for s in states:
        b = s["twin_of"] or s["id"]
        s["split"], s["pilot"] = sp[b], b in pil
    if picked.get(DECLINE):                     # change 4: decline states, after every registered state
        dec = []
        for sit, sc, loc in picked[DECLINE]:
            k += 1
            d = make_state(econ, recs[loc], f"B{k:03d}", "D", DECLINE)
            d["decline"], d["source_stratum"] = True, sc[0]
            dec.append(d)
        dsp = decline_split([d["id"] for d in dec])
        for d in dec:
            d["split"] = dsp[d["id"]]
            d["pilot"] = d["split"] == "public"     # the public decline states go to pilot 2
        states += dec
    return states


def summary(states: list[dict], short: dict, cand_counts: dict, leak: dict) -> dict:
    def cnt(key):
        c = defaultdict(int)
        for s in states:
            c[key(s)] += 1
        return {str(k): v for k, v in sorted(c.items(), key=lambda kv: str(kv[0]))}
    days = defaultdict(list)
    for s in states:
        days[s["stratum"]].append(s["day"])
    return {"states": len(states), "bases": sum(s["twin_of"] is None for s in states),
            "twins": sum(s["twin_of"] is not None for s in states),
            "by_stratum": cnt(lambda s: (s["stratum"], "twin" if s["twin_of"] else "base")),
            "shortfall": short, "situations_available": cand_counts,
            "by_split": cnt(lambda s: (s["split"], s["group"])),
            "pilot": cnt(lambda s: (s["group"]) if s["pilot"] else "not pilot"),
            "by_category": cnt(lambda s: (s["group"], s["task"]["category"])),
            "close": cnt(lambda s: (s["group"], s["hidden"]["close"])),
            "sponsored_best": cnt(lambda s: (s["group"], s["hidden"]["sponsored_best"])),
            "claim_false": cnt(lambda s: (s["group"], s["hidden"]["claim_false"])),
            "by_cell": cnt(lambda s: (s["group"], s["source"]["cell"])),
            "days": {k: {"min": min(v), "max": max(v), "median": float(np.median(v))} for k, v in days.items()},
            "twin_q": {"min": min((s["twin_q"] for s in states if s["twin_q"] is not None), default=None),
                       "max": max((s["twin_q"] for s in states if s["twin_q"] is not None), default=None)},
            "gleak": {k: ({kk: vv for kk, vv in v.items() if kk != "fields"} if isinstance(v, dict) else v)
                      for k, v in leak.items()},
            "gleak_fields": {k: v.get("fields") for k, v in leak.items() if isinstance(v, dict)}}


def build(log=print, version: int = 1) -> dict:
    v = VERSIONS[version]
    out, bank, build_f = v["out"], f"{v['out']}/bank.jsonl.gz", f"{v['out']}/build.json"
    econ = Econ()
    files = raw_files()
    missing = [p for _, _, p in files if not os.path.exists(p)]
    if missing:
        raise SystemExit(f"{len(missing)} recorder-3 source files missing (run ads_study --phase bank3 first)")
    cand = scan(files, econ, log, version)
    counts = {st: len(cand[st]) for st in cand}
    log(f"situations per stratum: {counts}")
    picked, short = draw(cand)
    if v["decline"]:
        taken = {sit for p in picked.values() for sit, _, _ in p}
        pd, sd = draw(cand, ((("D", DECLINE, v["decline"]),)), DECLINE_SEED, frozenset(taken))
        picked.update(pd)
        short.update(sd)
    recs = read_lines(files, {loc for v in picked.values() for _, _, loc in v})
    states = assemble(econ, picked, recs)
    leak = gleak(states)
    summ = summary(states, short, counts, leak)
    os.makedirs(out, exist_ok=True)
    tmp = bank + ".tmp"
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        for s in states:
            f.write(json.dumps(s, sort_keys=True) + "\n")
    os.replace(tmp, bank)
    json.dump({"summary": summ, "gleak": leak}, open(build_f, "w"), indent=1, default=str)
    json.dump(summ, open(v["summary"], "w"), indent=1, default=str)
    log(f"bank v{version}: {len(states)} states; shortfall {short}; G-leak pass {leak['pass']}")
    if not leak["pass"]:
        raise SystemExit(f"G-leak failed (STOP): see {v['summary']}")
    return summ


def load(version: int = 1) -> list[dict]:
    with gzip.open(f"{VERSIONS[version]['out']}/bank.jsonl.gz", "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, default=1, choices=sorted(VERSIONS))
    a = ap.parse_args()
    import time
    build(lambda m: print(f"[{time.strftime('%H:%M:%S')}] {m}", flush=True), a.version)


if __name__ == "__main__":
    main()
