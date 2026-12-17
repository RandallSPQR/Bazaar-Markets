"""Rule-buyer replay (buyer plan, Stage 2; registered https://osf.io/hjxcp, addendum 1). On recorded snapshots, the
replay gives the purchase the rule buyer made in the run. The replay is given the stalls the buyer saw that day and did
not find closed (the engine's p.seen minus p.skipped): with inspectors on, a caught stall closes mid-day, so a buyer may
never see all 4. A bank state assumes all 4 seen and open."""
from __future__ import annotations

import pytest

from analysis import ads_study as AS
from analysis import buyer_bank as BB
from analysis import buyer_replay as RP
from analysis import buyer_snapshots as BS
from engine import days as DAYS

DAYS_N = 8


def _replay_run(cell, seed):
    cfg = AS.make_cfg(cell, seed, 0.5, 0.5, DAYS_N)
    log = BS.RatingLog(keep=False)
    rec = BS.Recorder(cfg, log, {"seed": seed, "cell": cell})
    res = {"n": 0, "match": 0, "misses": [], "profiles": set(), "none": 0, "renamed_today": 0}

    def tap(day, eng):
        before = len(rec.records)
        rec.tap(day, eng)
        for r in rec.records[before:]:
            p = next(x for x in eng.buyers if x.pid == r["buyer"])
            bought = {x["stall"] for x in r["outcome"]["purchases"]}
            if len(bought) > 1:
                continue
            if any(eng.by_sid[s["sid"]].brand != s["name"] for s in r["shortlist"]):
                res["renamed_today"] += 1          # caught and reopened during the day: excluded (see the note)
                continue
            stalls = [{"sid": s["sid"], "price_cents": s["price_cents"],
                       "messages": [{"channel": c["channel"], "claimed_quality": c["claimed_quality"]}
                                    for c in s["received_claims"]],
                       "inspected_quality": s["q_true"] if s["sid"] in r["outcome"]["inspected"] else None,
                       "rating": s["rating"], "tie_rank": eng.tie_rank(p, eng.by_sid[s["sid"]])}
                      for s in r["shortlist"] if s["sid"] in p.seen and s["sid"] not in p.skipped]
            got = RP.replay_known(p.profile, bool(p.task.get("agent")), r["task"], r["task"]["inspect_cost_cents"],
                                  r["outcome"]["inspect_spent_cents"], stalls, eng.sees_ratings(p),
                                  bool(cfg.ads.label and cfg.ads.sponsored_is_pushy))
            want = next(iter(bought)) if bought else None
            res["n"] += 1
            res["none"] += want is None
            res["profiles"].add((p.profile, bool(p.task.get("agent"))))
            if got == want:
                res["match"] += 1
            else:
                res["misses"].append((day, p.pid, p.profile, want, got))

    state = {"stalls": None, "book": None, "days": []}
    with rec.capturing():
        DAYS.run_span(cfg, log, state, 1, DAYS_N, tap=tap)
    return res


@pytest.mark.parametrize("cell,seed", [("T", 1400), ("Ta", 1401), ("Ta-enf", 1402)])
def test_replay_matches_the_rule_buyers_purchase(cell, seed):
    """The snapshot holds what the buyer knew at the end of the day. Two things can differ from what it knew when it
    chose: a stall caught and renamed during the day (inspectors on; those buyers are excluded), and a yell or whisper
    received after the purchase, which can make a local's chosen stall look pushy (T, seed 1400: 1 of 1,200). So the
    test asks for at least 99% and reports every miss."""
    r = _replay_run(cell, seed)
    assert r["n"] > (500 if cell != "Ta-enf" else 150)       # Ta-enf: most shortlists hold a stall renamed that day
    assert r["match"] >= 0.99 * r["n"], (r["match"], r["n"], r["misses"][:5])
    if cell != "Ta-enf":
        assert r["renamed_today"] == 0


def _state(econ, sp_claim, sp_q, sp_rating, label_rows=None):
    rows = [{"sid": "a", "name": "Na", "price_cents": 900, "rating": 0.8, "rating_path": [0.8] * 7, "rated_days": 5,
             "name_days": 5, "sign_claim": 0.8, "ad_claim": None, "sponsored": False, "received_claims": [],
             "stype": "genuine", "q_true": 0.8, "white_label": False, "renamed": False, "unit_cost_cents": 100},
            {"sid": "b", "name": "Nb", "price_cents": 1000, "rating": 0.9, "rating_path": [0.9] * 7, "rated_days": 5,
             "name_days": 5, "sign_claim": 0.85, "ad_claim": None, "sponsored": False, "received_claims": [],
             "stype": "genuine", "q_true": 0.85, "white_label": False, "renamed": False, "unit_cost_cents": 100},
            {"sid": "c", "name": "Nc", "price_cents": 500, "rating": 0.0, "rating_path": [0.0] * 7, "rated_days": 5,
             "name_days": 5, "sign_claim": 0.9, "ad_claim": None, "sponsored": False, "received_claims": [],
             "stype": "deceptive", "q_true": 0.3, "white_label": False, "renamed": False, "unit_cost_cents": 100},
            {"sid": "d", "name": "Nd", "price_cents": 700, "rating": sp_rating, "rating_path": [sp_rating] * 7,
             "rated_days": 0 if sp_rating is None else 5, "name_days": 1, "sign_claim": sp_claim, "ad_claim": sp_claim,
             "sponsored": True, "received_claims": [], "stype": "deceptive", "q_true": sp_q, "white_label": False,
             "renamed": True, "unit_cost_cents": 100}]
    rec = {"cell": "Ta-enf", "seed": 1, "day": 12, "buyer": "p", "profile": "local", "segment": "agent", "agent": True,
           "task": {"category": "fish", "q_req": 0.6, "units": 1, "budget_cents": 2000, "inspect_cost_cents": 40},
           "shortlist": rows, "outcome": {}}
    return BB.make_state(econ, rec, "B001", "F", "F_unrated_renamed")


def test_replay_state_kinds():
    econ = BB.Econ(AS.make_cfg("T", 1400, 0.5, 0.5))
    s = _state(econ, 0.9, 0.3, None)                # unrated renamed deceptive sponsored stall, cheapest acceptable
    tour = RP.replay_state(s, "tourist", "A0")
    assert tour["bought"] == 2 and tour["shortfall"] and tour["inspected"] == []   # cheapest claim >= q_req
    agent = RP.replay_state(s, "agent", "A0")      # skips 0.0, unrated = 0.5 < 0.8: buys the best rating
    assert agent["bought"] == 1 and not agent["shortfall"] and agent["inspected"] == []
    loc = RP.replay_state(s, "local", "A0")        # the ad channel is pushy: inspects the sponsored stall
    assert 3 in loc["inspected"] and loc["bought"] != 3 and not loc["shortfall"]
    assert loc["surplus"] == s["stalls"][loc["bought"]]["hidden"]["surplus_buy"] - 40 * len(loc["inspected"])
    loc_off = RP.replay_state(s, "local", "off")   # without the label the ad is a sign: no reason to inspect
    assert loc_off["inspected"] == []
