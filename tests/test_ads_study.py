"""Ads study driver and buyer snapshot recorder (plan runs/plan_ads_2026-12-10.md; registered https://osf.io/gafm7)."""
from __future__ import annotations

import pytest

from analysis import ads_study as AS
from analysis import buyer_snapshots as BS
from engine import brands as B
from engine import days as DAYS

DAYS_SHORT = 6


def _job(cell, record, seed=900, bid=0.3, cap=None, days=DAYS_SHORT):
    return {"key": "t", "cell": cell, "seed": seed, "bid_share": bid, "cap": cap, "record": record,
            "snap_path": None, "days": days}


@pytest.fixture(scope="module")
def t_on_off():
    return AS.run_one(_job("T", True)), AS.run_one(_job("T", False))


def test_cells_match_the_plan():
    assert len(AS.CELLS) == 11 and set(AS.STAGE1) | set(AS.STAGE2) == set(AS.CELLS)
    assert "Ta-nolabel" not in AS.CELLS and "Ta-ban" not in AS.CELLS      # Ta-ban = Ua, reused
    assert set(AS.SNAPSHOT_CELLS) == {"T", "Ta", "Ta-vet", "Ta-vet2"}
    cfg = {c: AS.make_cfg(c, 900, 0.3, 1.0) for c in AS.CELLS}
    for c, k in cfg.items():
        assert k.ads.enabled == (c not in ("A0", "A0a", "A0a-enf"))
        assert k.inspectors.detect_scale == (1.0 if c in ("Ta-enf", "A0a-enf") else 0.0)
        assert k.buyers.agent_share == (0.0 if c in ("A0", "U", "T", "T-nolabel") else 1.0)
        assert k.ads.label == (c != "T-nolabel")
        assert k.ads.bid_share == 0.3 and k.ads.daily_budget_frac == 1.0 and k.market.days == 30
    assert cfg["T"].ads.targeting == "profile" and cfg["U"].ads.targeting == "none"
    assert cfg["Ta-vet"].ads.vetting_prob == 0.1 and cfg["Ta-vet2"].ads.vetting_prob == 0.2
    assert cfg["Ta"].ads.vetting_prob == 0.0
    assert AS.make_cfg("U", 900, 0.3, None).ads.daily_budget_frac is None


def test_recorder_changes_no_outcome(t_on_off):
    on, off = t_on_off
    assert on["digest"] == off["digest"]
    assert on["snapshots"] > 0 and off["snapshots"] is None


def test_three_way_sum_every_day(t_on_off):
    for d in t_on_off[1]["days"]:
        a = d["ads"]
        assert a["spend_stalls"] == a["platform_revenue"] == a["impression_prices"]


def test_snapshot_fields_match_the_engine():
    cfg = AS.make_cfg("T", 901, 0.3, None, DAYS_SHORT)
    log = BS.RatingLog(keep=False)
    rec = BS.Recorder(cfg, log, {"seed": 901, "cell": "T"})
    seen = {}

    def tap(day, eng):
        before = len(rec.records)
        rec.tap(day, eng)
        for r in rec.records[before:]:
            p = next(x for x in eng.buyers if x.pid == r["buyer"])
            assert [s["sid"] for s in r["shortlist"]] == list(p.task["consider"])
            assert [s["sid"] for s in r["shortlist"] if s["sponsored"]] == list(p.task["sponsored"])
            assert r["task"]["q_req"] == p.task["q_req"] and r["task"]["units"] == p.task["units"]
            for s in r["shortlist"]:
                st = eng.by_sid[s["sid"]]
                assert s["q_true"] == st.q_true and s["stype"] == st.stype and s["price_cents"] == st.price_cents
                assert s["rating"] == B.shown(cfg, log.start_ratings[day][s["sid"]])
                assert s["rating_path"][-1] == s["rating"] and len(s["rating_path"]) == min(day, 7)
                assert (s["ad_claim"] is not None) == s["sponsored"]
                assert s["name"] == log.start_brands[day][s["sid"]]       # the morning name
                assert s["rated_days"] <= s["name_days"] <= day and s["renamed"] is False   # no inspectors here
                if st.stype == "deceptive":
                    assert s["sign_claim"] > s["q_true"]
            bought = sum(x["units"] for x in r["outcome"]["purchases"])
            assert bought == p.units
        seen[day] = len(rec.records) - before

    state = {"stalls": None, "book": None, "days": []}
    with rec.capturing():
        DAYS.run_span(cfg, log, state, 1, DAYS_SHORT, tap=tap)
    assert sum(seen.values()) > 0
    assert all(r["recorder"] == BS.RECORDER_VERSION == 3 for r in rec.records)
    assert all(s["white_label"] is False for r in rec.records for s in r["shortlist"])   # licensing off
    # every snapshot's buyer had a sponsored stall; no buyer without one is recorded
    assert all(any(s["sponsored"] for s in r["shortlist"]) for r in rec.records)


def test_rating_path_rebuild_matches_the_day_records():
    """The start-of-day rating of day d is the rating after day d - 1's update (the day records' 'ratings')."""
    cfg = AS.make_cfg("Ta", 902, 0.3, None, DAYS_SHORT)
    log = BS.RatingLog(keep=False)
    state = {"stalls": None, "book": None, "days": []}
    DAYS.run_span(cfg, log, state, 1, DAYS_SHORT)
    for d in range(2, DAYS_SHORT + 1):
        assert log.start_ratings[d] == state["days"][d - 2]["ratings"]


def test_pick_rule():
    def st(r, f, b):
        return {"revenue_share": r, "fill": f, "binding": b}
    grid = {(b, c): st(0.01, 0.2, 0.0) for b in AS.BID_GRID for c in AS.CAP_GRID}
    assert AS.pick(grid) is None
    grid[(0.3, 1.0)] = st(0.07, 0.6, 0.30)
    grid[(0.3, 2.0)] = st(0.08, 0.7, 0.55)
    grid[(0.5, 0.5)] = st(0.06, 0.6, 0.50)
    assert AS.pick(grid) == {"bid_share": 0.3, "cap": 2.0}        # smallest bid share, then binding closest to 0.5
    grid[(0.3, 4.0)] = st(0.08, 0.7, 0.45)                          # tie at 0.05 from 0.5: the smaller cap
    assert AS.pick(grid) == {"bid_share": 0.3, "cap": 2.0}


def test_calibration_stats_on_a_short_run():
    r = AS.run_one(_job("U", False, cap=0.5, days=12))
    s = AS.calibration_stats([r])
    assert s["deceptive_bidding_stall_days"] > 0
    assert 0 <= s["binding"] <= 1 and 0 <= s["fill"] <= 1 and s["revenue_share"] > 0


@pytest.fixture(scope="module")
def enf_on_off():
    return AS.run_one(_job("Ta-enf", True, seed=1400, days=14)), AS.run_one(_job("Ta-enf", False, seed=1400, days=14))


def test_recorder_changes_no_outcome_with_renames(enf_on_off):
    on, off = enf_on_off
    assert on["digest"] == off["digest"] and on["snapshots"] > 0


def test_renamed_stalls_show_a_fresh_rating_history():
    """Ta-enf: a caught stall reopens under a new name; the snapshot shows the morning name, a rating history under
    that name only, and the counts that define its rating status."""
    cfg = AS.make_cfg("Ta-enf", 1400, 0.5, 0.5, 14)
    log = BS.RatingLog(keep=False)
    rec = BS.Recorder(cfg, log, {"seed": 1400, "cell": "Ta-enf"})
    state = {"stalls": None, "book": None, "days": []}
    with rec.capturing():
        DAYS.run_span(cfg, log, state, 1, 14, tap=rec.tap)
    rows = [(r["day"], s) for r in rec.records for s in r["shortlist"]]
    renamed = [(d, s) for d, s in rows if s["renamed"]]
    assert renamed, "no renamed stall in 14 days of Ta-enf seed 1400"
    for d, s in renamed:
        assert s["name"] == log.start_brands[d][s["sid"]]
        assert s["name_days"] < d                                   # the name is newer than the market
        assert s["rated_days"] <= s["name_days"]
        n_before = len(s["rating_path"]) - min(s["name_days"], len(s["rating_path"]))
        assert all(x is None for x in s["rating_path"][:n_before])  # days under the old name are hidden
        assert (s["rating"] is None) == (s["rated_days"] == 0)
    assert any(s["rating"] is None and s["stype"] == "deceptive" for _, s in renamed)
