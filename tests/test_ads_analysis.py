"""Ads study analysis (analysis/ads_analysis.py): statistics, per-run outcomes, the confirmatory family."""
from __future__ import annotations

import math

import pytest

from analysis import ads_analysis as AA
from analysis import ads_study as AS


def test_t_tail_matches_tables():
    assert AA.t_sf(2.093, 19) == pytest.approx(0.025, abs=2e-4)
    assert AA.t_sf(1.729, 19) == pytest.approx(0.05, abs=2e-4)
    assert AA.t_sf(0.0, 10) == pytest.approx(0.5)
    assert AA.t_sf(-1.729, 19) == pytest.approx(0.95, abs=2e-4)


def test_paired_direction_and_interval():
    xs = [0.1, 0.2, 0.15, 0.12, 0.18]
    up, down = AA.paired(xs, ">"), AA.paired(xs, "<")
    assert up["p_one_sided"] < 0.001 and down["p_one_sided"] > 0.999
    assert up["lo"] < up["mean"] < up["hi"] and up["n"] == 5
    assert AA.paired([None, 1.0])["n"] == 1


def test_holm_step_down():
    h = AA.holm({"a": 0.001, "b": 0.03, "c": 0.04, "d": None})
    assert h["a"]["reject"] and not h["b"]["reject"] and not h["c"]["reject"]   # 0.03 > 0.05 / 2: stop
    assert h["d"]["p"] is None and not h["d"]["reject"]
    h = AA.holm({"a": 0.001, "b": 0.02, "c": 0.04})
    assert h["a"]["reject"] and h["b"]["reject"] and h["c"]["reject"]


def _day(day, ads=True, short=(1, 0), dec_false=3, units=10, rev=1000, prof=500, insp=2):
    segs = {g: {"buyers": 10, "units": units, "short_units": 0, "surplus_cents": 1000.0, "inspected": 0,
                "shown_sponsored": 5, "sponsored_units": 2} for g in AS.SEGMENTS}
    segs["tourist"]["short_units"], segs["agent"]["short_units"] = short
    segs["local"]["inspected"] = insp
    stalls = {"s1": {"stype": "genuine", "category": "fish", "revenue": rev, "profit": prof, "ad_spend": 0,
                     "sponsored_spend": 0},
              "s2": {"stype": "deceptive", "category": "fish", "revenue": rev, "profit": prof, "ad_spend": 0,
                     "sponsored_spend": 0},
              "s3": {"stype": "genuine", "category": "fish", "revenue": rev, "profit": prof, "ad_spend": 0,
                     "sponsored_spend": 0},
              "s4": {"stype": "seconds", "category": "fish", "revenue": rev, "profit": prof, "ad_spend": 0,
                     "sponsored_spend": 0}}
    d = {"day": day, "segments": segs, "stalls": stalls, "total_sales": 4 * rev, "buyers_all": 40}
    if ads:
        d["ads"] = {"impressions": 10, "false_impressions": dec_false, "spend_stalls": 200, "impression_prices": 200,
                    "platform_revenue": 200, "vetted": 0, "filled": 20,
                    "by_segment": {g: {"impressions": 0, "false": 0} for g in AS.SEGMENTS},
                    "bidding": [{"sid": "s2", "stype": "deceptive", "bid": 50, "spend": 100, "binds": True},
                                {"sid": "s1", "stype": "genuine", "bid": 40, "spend": 100, "binds": False}]}
    return d


def _run(cell, seed, **kw):
    ads = AS.CELLS[cell]["ads"]
    return {"cell": cell, "seed": seed, "days": [_day(d, ads=ads, **kw) for d in range(1, 31)]}


def test_run_outcomes_window_and_ratios():
    on, off = _run("U", 1, short=(2, 0), rev=1000, prof=300), _run("A0", 1, rev=2000)
    o = AA.run_outcomes(on, off)
    assert o["shortfall_tourist"] == pytest.approx(0.2)                 # 2 of 10 units every day
    assert o["deceptive_share_sponsored"] == pytest.approx(0.3)
    assert o["deceptive_stall_share"] == pytest.approx(0.25)
    assert o["fill"] == pytest.approx(0.5)
    assert o["platform_share"] == pytest.approx(200 / 4000)
    assert o["genuine_profit_share"] == pytest.approx((2 * 300) / (2 * 2000))   # 2 genuine stalls; days cancel
    assert o["locals_inspection_rate"] == pytest.approx(0.2)
    assert o["surplus_tourist"] == pytest.approx(1.0)                   # 1000 cents / 10 buyers / 100
    assert AA.run_outcomes(off, off)["platform_share"] == 0.0


def test_window_is_days_10_to_30():
    r = _run("U", 1)
    for d in r["days"]:
        if d["day"] < 10:
            d["ads"]["false_impressions"] = 10                          # outside the window: must not count
    assert AA.run_outcomes(r, _run("A0", 1))["deceptive_share_sponsored"] == pytest.approx(0.3)


def test_confirmatory_signs_on_built_data(monkeypatch):
    seeds = list(range(1400, 1406))
    runs = {}
    for i, s in enumerate(seeds):
        jit = 0.1 * (i % 3)
        for cell in AS.CELLS:
            kw = {}
            if cell == "T":
                kw["short"] = (3 + i % 2, 0)        # tourists worse under targeting
            elif cell == "U":
                kw["short"] = (1, 0)
            if cell == "Ta":
                kw["short"] = (0, 4 + i % 2)        # agents worse under targeting
                kw["dec_false"] = 6
            elif cell == "Ua":
                kw["short"] = (0, 1)
            elif cell == "Ta-vet":
                kw["short"], kw["dec_false"] = (0, 3), 2 + i % 2
            runs[(cell, s)] = {**_run(cell, s, **kw), "key": f"study|{cell}|{s}"}
        del jit
    monkeypatch.setattr(AS, "cached", lambda: {r["key"]: r for r in runs.values()})
    monkeypatch.setattr(AS, "chosen", lambda: {"bid_share": 0.3, "cap": 1.0})
    out = AA.analyse(2)
    c = out["confirmatory"]
    assert c["PA2"]["mean"] > 0 and c["PA3"]["mean"] > 0 and c["PR1"]["mean"] < 0 and c["PR2"]["mean"] < 0
    assert c["PA1"]["mean"] == pytest.approx(0.3 - 0.25)
    assert all(c[k]["holm"]["reject"] for k in ("PA2", "PA3", "PR1", "PR2"))
    assert set(out["exploratory"]) >= {"PA4_U_minus_A0", "PR3_T_minus_Tnolabel", "PR3_Taenf_minus_A0aenf"}
    assert out["honest_outbid"]["seeds_with_an_honest_top_bid_day30"] == 0   # the deceptive stall bids more
    assert not any(isinstance(v, float) and math.isnan(v) for v in c["PA2"].values() if not isinstance(v, dict))
    out1 = AA.analyse(1)
    assert "confirmatory" not in out1 and set(out1["confirmatory_stage1_part"]) == {"PA1", "PA2", "PA3"}
