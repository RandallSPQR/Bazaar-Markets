"""Buyer plan addendum 1 (registered on https://osf.io/hjxcp 2026-12-17): source cell Ta-enf-wl and recorder 3."""
from __future__ import annotations

import pytest

from analysis import ads_study as AS
from analysis import buyer_snapshots as BS
from engine import days as DAYS
from engine.bazaar import BazaarEngine

DAYS_WL = 11          # past the licence day (8), so entrants are unrated, then rated


def test_wl_cell_is_ta_enf_plus_licensing_and_slow_new_names():
    wl, enf = AS.make_cfg(AS.WL_CELL, 1500, 0.5, 0.5), AS.make_cfg("Ta-enf", 1500, 0.5, 0.5)
    assert AS.WL_CELL not in AS.CELLS and len(AS.CELLS) == 11          # not an ads-study cell
    for k in ("enabled", "targeting", "label", "vetting_prob", "bid_share", "daily_budget_frac"):
        assert getattr(wl.ads, k) == getattr(enf.ads, k)
    assert wl.inspectors.detect_scale == 1.0 and wl.buyers.agent_share == 1.0 and wl.market.days == 30
    assert wl.ratings.prior_n == 5.0 and wl.ratings.prior_scope == "new"
    assert wl.licensing.quality == "contract" and wl.licensing.brand == "white_label"
    assert wl.licensing.white_label_tier == "genuine"
    stalls = {st.sid: st for st in BazaarEngine(enf).stalls}
    sch = wl.licensing.schedule
    assert len(sch) == len(wl.market.categories)
    assert sorted(stalls[o].category for o in sch) == sorted(wl.market.categories)
    assert all(stalls[o].stype == "genuine" and v == {"day": 8, "n": 6} for o, v in sch.items())
    assert AS.wl_owners(1500) == sch                                   # deterministic
    assert any(AS.wl_owners(s) != sch for s in range(1501, 1506))      # and seed-specific


def test_owner_draw_follows_the_registered_stream():
    import numpy as np
    cfg = AS.make_cfg("Ta-enf", 1503, 0.5, 0.5)
    stalls = sorted(BazaarEngine(cfg).stalls, key=lambda st: st.idx)
    rng = np.random.default_rng([1503, 2026, 12, 14])
    want = {}
    for cat in cfg.market.categories:
        gen = [st.sid for st in stalls if st.category == cat and st.stype == "genuine"]
        want[gen[int(rng.integers(len(gen)))]] = {"day": 8, "n": 6}
    assert AS.wl_owners(1503) == want


@pytest.fixture(scope="module")
def wl_run():
    cfg = AS.make_cfg(AS.WL_CELL, 1500, 0.5, 0.5, DAYS_WL)
    log = BS.RatingLog(keep=False)
    rec = BS.Recorder(cfg, log, {"seed": 1500, "cell": AS.WL_CELL})
    truth: dict = {}

    def tap(day, eng):
        truth[day] = {st.sid: (st.white_label, st.stype, st.q_true, st.licensed_from) for st in eng.stalls}
        rec.tap(day, eng)

    state = {"stalls": None, "book": None, "days": []}
    with rec.capturing():
        DAYS.run_span(cfg, log, state, 1, DAYS_WL, tap=tap)
    return cfg, rec, truth


def test_recorder3_changes_no_outcome_in_the_wl_cell():
    job = {"key": "t", "cell": AS.WL_CELL, "seed": 1501, "bid_share": 0.5, "cap": 0.5, "snap_path": None,
           "days": DAYS_WL}
    on, off = AS.run_one({**job, "record": True}), AS.run_one({**job, "record": False})
    assert on["digest"] == off["digest"] and on["snapshots"] > 0
    for d in off["days"]:
        a = d["ads"]
        assert a["spend_stalls"] == a["platform_revenue"] == a["impression_prices"]
    assert off["guards"] == {"stuck_buyers": 0, "idle_choosers": 0}


def test_white_labels_enter_on_day_8_and_are_recorded(wl_run):
    cfg, rec, truth = wl_run
    assert all(r["recorder"] == 3 for r in rec.records)
    assert not any(wl for d in range(1, 8) for wl, *_ in truth[d].values())
    labels = {sid for sid, (wl, *_) in truth[8].items() if wl}
    assert len(labels) == 6 * len(cfg.market.categories)
    owners = cfg.licensing.schedule
    for sid in labels:
        wl, stype, q, owner = truth[8][sid]
        assert stype != "genuine" and owner in owners and q == truth[8][owner][2]   # owner's genuine quality
    rows = [(r["day"], s) for r in rec.records for s in r["shortlist"]]
    assert all("white_label" in s for _, s in rows)
    wl_rows = [(d, s) for d, s in rows if s["white_label"]]
    assert wl_rows and all(d >= 8 and s["sid"] in labels for d, s in wl_rows)
    assert all(s["white_label"] == truth[d][s["sid"]][0] for d, s in rows)
    for d, s in wl_rows:
        assert s["sign_claim"] == s["q_true"]                      # truthful claim at the owner's quality
        assert s["name_days"] == d - 7                              # a fresh name from the licence day
        assert all(x is None for x in s["rating_path"][: len(s["rating_path"]) - s["name_days"]])
    first = [s for d, s in wl_rows if d == 8]
    assert first and all(s["rating"] is None and s["rated_days"] == 0 for s in first)   # unrated on entry


def test_slow_prior_keeps_new_names_off_the_extremes(wl_run):
    """prior_n 5 at 0.5: a white label's first ratings sit between 0.5 and 1, a renamed deceptive stall's between 0
    and 0.5 (the addendum's 'early-rated' strata)."""
    _, rec, _ = wl_run
    rows = [s for r in rec.records for s in r["shortlist"] if s["rating"] is not None and 1 <= s["rated_days"] <= 2]
    wl = [s["rating"] for s in rows if s["white_label"]]
    ren = [s["rating"] for s in rows if s["renamed"] and s["stype"] == "deceptive" and not s["white_label"]]
    assert wl and all(0.5 < x < 1.0 for x in wl)
    assert all(0.0 <= x < 0.5 for x in ren)
