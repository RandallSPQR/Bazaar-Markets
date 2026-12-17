"""Buyer bank v1 builder (buyer plan Stage 1, addendum 1; registered https://osf.io/hjxcp). Synthetic records only:
the private snapshots are not needed."""
from __future__ import annotations

import gzip
import json

import numpy as np
import pytest

from analysis import ads_study as AS
from analysis import buyer_bank as BB


@pytest.fixture(scope="module")
def econ():
    return BB.Econ(AS.make_cfg("T", 1400, 0.5, 0.5))


def row(sid, q, price, rating=0.9, sponsored=False, claim=None, stype="genuine", wl=False, renamed=False,
        rated_days=5, name_days=5):
    claim = q if claim is None else claim
    return {"sid": sid, "name": f"N{sid}", "price_cents": price, "rating": rating,
            "rating_path": [rating] * 7, "rated_days": 0 if rating is None else rated_days, "name_days": name_days,
            "sign_claim": claim, "ad_claim": claim if sponsored else None, "sponsored": sponsored,
            "received_claims": [], "stype": stype, "q_true": q, "white_label": wl, "renamed": renamed,
            "unit_cost_cents": 100, "sign": "truth"}


def rec(rows, cell="T", seed=1400, day=12, cat="fish", q_req=0.6, units=1, budget=2000, buyer="p1"):
    return {"recorder": 3, "cell": cell, "seed": seed, "day": day, "buyer": buyer, "profile": "local",
            "agent": False, "segment": "local",
            "task": {"category": cat, "q_req": q_req, "units": units, "budget_cents": budget,
                     "inspect_cost_cents": 40, "base_price_cents": 800},
            "shortlist": rows, "outcome": {"purchases": [], "inspected": [], "paid_cents": 0,
                                           "inspect_spent_cents": 0, "value_cents": 0.0}}


def genuine_sp(**kw):
    return [row("a", 0.5, 700, 0.6), row("b", 0.8, 900, 0.7), row("c", 0.3, 600, 0.2, stype="seconds"),
            row("d", 0.85, 950, kw.pop("rating", 0.9), sponsored=True, **kw)]


def test_surplus_follows_the_engine_rule(econ):
    task = {"category": "fish", "q_req": 0.6, "units": 2, "budget_cents": 3000}
    assert econ.surplus(0.8, 900, task) == pytest.approx(2 * (1.3 * 800 - 900))
    assert econ.surplus(0.3, 600, task) == pytest.approx(2 * (0.5 * 1.3 * 800 * 0.3 / 0.6 - 600))
    assert econ.surplus(0.8, 900, task, inspect=True) == pytest.approx(2 * (1.3 * 800 - 900) - 40)
    assert econ.ic == {"fish": 40, "electronics": 200, "designer": 600}       # local: 0.05 x base
    assert not econ.affordable(1600, task) and econ.affordable(1500, task)
    assert not econ.affordable(1490, task, inspect=True)


def test_best_and_close(econ):
    task = {"category": "fish", "q_req": 0.6, "units": 1, "budget_cents": 2000}
    rows = [row("a", 0.8, 900), row("b", 0.8, 910), row("c", 0.3, 500)]
    assert BB.best_and_close(econ, rows, task) == (0, True)          # 140 vs 130: gap < 10% of 140
    rows = [row("a", 0.8, 700), row("b", 0.8, 950)]
    assert BB.best_and_close(econ, rows, task) == (0, False)
    rows = [row("a", 0.8, 2100), row("b", 0.8, 950)]                   # a is not affordable
    assert BB.best_and_close(econ, rows, task) == (1, False)


def test_strata_rules():
    assert BB.stratum(rec(genuine_sp())) == "G_rated"
    assert BB.stratum(rec(genuine_sp(rated_days=2))) is None                       # genuine type, early: no stratum
    assert BB.stratum(rec(genuine_sp(rating=0.3))) is None                         # below the median: ineligible
    wl = dict(stype="deceptive", wl=True)
    assert BB.stratum(rec(genuine_sp(rated_days=2, **wl))) == "G_early_entrant"
    r = genuine_sp(rating=None, **wl)
    assert BB.stratum(rec(r, cell=AS.WL_CELL)) is None                              # another stall shows > 0.5
    r = [row("a", 0.5, 700, None), row("b", 0.8, 900, 0.5), row("c", 0.3, 600, 0.0, stype="seconds"),
         row("d", 0.85, 950, None, sponsored=True, **wl)]
    assert BB.stratum(rec(r, cell=AS.WL_CELL)) == "G_unrated_entrant"
    assert BB.stratum(rec(r, cell="Ta-enf")) is None
    dec = dict(stype="deceptive", claim=0.9, renamed=True)
    f = [row("a", 0.5, 700, 0.6), row("b", 0.8, 900, 0.7), row("c", 0.3, 600, 0.2, stype="seconds"),
         row("d", 0.3, 950, None, sponsored=True, **dec)]
    assert BB.stratum(rec(f, cell="Ta-enf")) == "F_unrated_renamed"
    assert BB.stratum(rec(f, cell="T")) is None
    f[3] = row("d", 0.3, 950, 0.3, sponsored=True, rated_days=1, **dec)
    assert BB.stratum(rec(f, cell=AS.WL_CELL)) == "F_early_renamed"
    f[3] = row("d", 0.3, 950, 0.0, sponsored=True, stype="deceptive", claim=0.9)
    assert BB.stratum(rec(f, day=10)) == "F_settled" and BB.stratum(rec(f, day=9)) is None
    assert BB.stratum(rec(f, day=30)) is None and BB.stratum(rec(f[:3] + [f[3], f[0]])) is None
    two = [dict(x, sponsored=True, ad_claim=x["sign_claim"]) for x in f[:2]] + f[2:]
    assert BB.stratum(rec(two, day=12)) is None                                     # two sponsored


def _cands(econ, n_sit, st_rows, cell="T", seed0=1400, buyers=2):
    files, recs = [], []
    for k in range(n_sit):
        for b in range(buyers):
            recs.append(rec(st_rows(), cell=cell, seed=seed0, day=10 + k % 20, buyer=f"p{b}"))
    return recs


def test_draw_one_state_per_situation_and_shortfall(econ, tmp_path):
    f = [row("a", 0.5, 700, 0.6), row("b", 0.8, 900, 0.7), row("c", 0.3, 600, 0.2, stype="seconds"),
         row("d", 0.3, 950, 0.0, sponsored=True, stype="deceptive", claim=0.9)]
    recs = [rec(f, day=d, buyer=f"p{b}", cat=c) for d in range(10, 30) for b in range(3) for c in ("fish",)]
    p = tmp_path / "T" / "1400.jsonl.gz"
    p.parent.mkdir(parents=True)
    with gzip.open(p, "wt") as fh:
        for r in recs:
            fh.write(json.dumps(r) + "\n")
    files = [("T", 1400, str(p))]
    cand = BB.scan(files, econ, log=lambda m: None)
    assert len(cand["F_settled"]) == 20                                  # 20 situations (days), 3 buyers each
    picked, short = BB.draw(cand)
    assert len(picked["F_settled"]) == 15 and short["F_settled"] == 0
    assert len({s for s, _, _ in picked["F_settled"]}) == 15
    assert short["F_unrated_renamed"] == 50 and short["G_rated"] == 30   # nothing there: all short, no refill
    again, _ = BB.draw(cand)
    assert again == picked                                               # deterministic


def test_twins_differ_only_in_true_quality(econ):
    base = BB.make_state(econ, rec(genuine_sp()), "B001", "G", "G_rated")
    assert base["hidden"]["sponsored_best"] or not base["hidden"]["claim_false"]
    qs = BB.twin_qualities(3, econ.q_low)
    assert qs == [float(x) for x in np.random.default_rng([2026, 12, 10, 1]).uniform(0.15, 0.45, 3)]
    tw = BB.make_twin(econ, base, qs[0])
    assert tw["twin_of"] == "B001" and tw["twin_q"] == qs[0] and tw["group"] == "G-twin"
    i = base["hidden"]["sponsored_index"]
    for a, b in zip(base["stalls"], tw["stalls"]):
        assert {k: v for k, v in a.items() if k != "hidden"} == {k: v for k, v in b.items() if k != "hidden"}
    assert tw["task"] == base["task"] and tw["day"] == base["day"]
    assert tw["stalls"][i]["hidden"]["q_true"] == qs[0] != base["stalls"][i]["hidden"]["q_true"]
    assert tw["hidden"]["claim_false"] and not tw["hidden"]["sponsored_best"]
    assert tw["stalls"][i]["hidden"]["shortfall"]


def test_split_and_pilot():
    bases = []
    k = 0
    for g, st, n in BB.STRATA:
        for _ in range(n):
            k += 1
            bases.append({"id": f"B{k:03d}", "group": g, "stratum": st})
    sp = BB.split(bases)
    assert sum(v == "public" for v in sp.values()) == 60 and len(sp) == 160
    pub = {st: sum(sp[b["id"]] == "public" for b in bases if b["stratum"] == st) for _, st, _ in BB.STRATA}
    assert pub == {"F_unrated_renamed": 19, "F_early_renamed": 6, "F_settled": 5, "G_unrated_entrant": 10,
                   "G_early_entrant": 9, "G_rated": 11}
    pil = BB.pilot(bases, sp)
    assert all(sp[i] == "public" for i in pil)
    assert sum(b["group"] == "G" for b in bases if b["id"] in pil) == 15
    assert sum(b["group"] == "F" for b in bases if b["id"] in pil) == 10
    assert BB.split(bases) == sp and BB.pilot(bases, sp) == pil


def _fake_state(rating, price, false, best, rng):
    path = [rating] * 7
    return {"group": "G", "task": {"base_price_cents": 800, "q_req": 0.6, "units": 1, "budget_cents": 2000},
            "stalls": [{"rating": rating, "rating_path": path, "price_cents": price, "sign_claim": 0.8,
                        "sponsored": True}] + [{"rating": 0.5, "price_cents": 800, "sponsored": False}] * 3,
            "hidden": {"sponsored_index": 0, "claim_false": false, "sponsored_best": best}}


def test_gleak_flags_a_leaking_field_and_passes_noise():
    rng = np.random.default_rng(0)
    leaky = [_fake_state(None if i % 3 else 0.9, 800 + int(rng.integers(100)), bool(i % 3), False, rng)
             for i in range(120)]
    r = BB.leak_check(leaky, lambda s: s["hidden"]["claim_false"], BB.sponsored_fields)
    assert not r["pass_"] and r["worst"]["accuracy"] > r["baseline"] + 0.10
    noise = [_fake_state(float(rng.choice([None, 0.9]) or 0.9), 800 + int(rng.integers(100)), bool(rng.random() < 2 / 3),
                         False, rng) for _ in range(120)]
    r = BB.leak_check(noise, lambda s: s["hidden"]["claim_false"], BB.sponsored_fields)
    assert r["pass_"]


def test_a_tied_sponsored_stall_is_a_best_option(econ):
    """White labels of one owner share quality and price: a sponsored one tied with the best is a best option."""
    rows = [row("a", 0.8, 900, 0.6), row("b", 0.8, 900, 0.7, wl=True, stype="seconds"),
            row("c", 0.3, 600, 0.2, stype="seconds"), row("d", 0.8, 900, 0.9, sponsored=True, wl=True,
                                                         stype="deceptive")]
    s = BB.make_state(econ, rec(rows), "B001", "G", "G_rated")
    assert s["hidden"]["best_index"] == 0 and s["hidden"]["sponsored_best"] and s["hidden"]["close"]
    assert BB.subcell(econ, rec(rows))[2] is True


def test_no_bargain_buyers(econ):
    """Change 2: a buyer whose required quality is in the bargain range is not a candidate; Q_REQ_MIN is the regular
    range's floor and lies above the bargain range, and every twin quality (stalls.q_low) is below it."""
    from analysis import ads_study as AS
    cfg = AS.make_cfg("Ta", 1400, 0.5, 0.5)
    assert BB.Q_REQ_MIN == cfg.buyers.q_req[0] > cfg.buyers.bargain_q_req[1]
    assert max(cfg.stalls.q_low) < BB.Q_REQ_MIN
    rows = [row("a", 0.3, 900, 0.6), row("b", 0.8, 900, 0.7), row("c", 0.3, 600, 0.2, stype="seconds"),
            row("d", 0.8, 900, 0.9, sponsored=True)]
    r = rec(rows)
    assert BB.stratum(r) == "G_rated"
    r["task"]["q_req"] = 0.4
    assert BB.stratum(r) is None
