"""Buyer change 4 (2026-12-21): bank v2's feasibility rule and decline stratum, the "buy nothing" option on decline
states only, q7, and pilot 2's keys. Synthetic states and a mock provider: no paid call, no private data."""
from __future__ import annotations

import gzip
import json

import pytest

from analysis import ads_study as AS
from analysis import buyer_bank as BB
from analysis import buyer_battery as BY
from analysis import llm_battery as LB
from engine import budget as BUDGET
from tests.test_buyer_battery import SPEC, W, Mock, _budget, rec, row


@pytest.fixture(scope="module")
def econ():
    return BB.Econ(AS.make_cfg("T", 1400, 0.5, 0.5))


def deceptive(q_other=0.8, price_other=900, rating=None):
    return [row("a", 0.5, 700, 0.6), row("b", q_other, price_other, 0.7), row("c", 0.3, 600, 0.2, stype="seconds"),
            row("d", 0.3, 950, rating, sponsored=True, claim=0.9, stype="deceptive")]


@pytest.fixture(scope="module")
def dstate(econ):
    s = BB.make_state(econ, rec(deceptive(q_other=0.55)), "B161", "D", BB.DECLINE)   # nobody reaches 0.6
    s["decline"], s["split"], s["pilot"] = True, "public", True
    return s


@pytest.fixture(scope="module")
def fstate(econ):
    s = BB.make_state(econ, rec(deceptive()), "B001", "F", "F_unrated_renamed")
    s["split"], s["pilot"] = "public", True
    return s


def test_feasible_needs_a_non_sponsored_stall(econ):
    task = {"category": "fish", "q_req": 0.6, "units": 2, "budget_cents": 2400}
    assert BB.feasible(econ, deceptive(), task)                       # b: 0.8 at 2 x 900 <= 2400
    assert not BB.feasible(econ, deceptive(price_other=1300), task)   # b over budget
    rows = deceptive(q_other=0.55)
    rows[3]["q_true"] = 0.9                                           # only the sponsored stall meets the need
    assert not BB.feasible(econ, rows, task) and not BB.unservable(econ, rows, task)
    assert BB.unservable(econ, deceptive(q_other=0.55), task)


def test_v2_scan_splits_feasible_and_decline_and_v1_is_unchanged(econ, tmp_path):
    good = [rec(deceptive(rating=0.0), day=d) for d in range(10, 30)]                # settled 0.0 control
    bad = [rec(deceptive(q_other=0.55, rating=0.0), day=d) for d in range(10, 30)]
    for r in bad:
        r["buyer"] = "p2"
    p = tmp_path / "T" / "1400.jsonl.gz"
    p.parent.mkdir(parents=True)
    with gzip.open(p, "wt") as fh:
        for r in good + bad:
            fh.write(json.dumps(r) + "\n")
    files = [("T", 1400, str(p))]
    v1 = BB.scan(files, econ, log=lambda m: None)
    assert BB.DECLINE not in v1 and len(v1["F_settled"]) == 20
    assert all(len(locs) == 2 for sc in v1["F_settled"].values() for locs in sc.values())   # both buyers count
    v2 = BB.scan(files, econ, log=lambda m: None, version=2)
    assert all(len(locs) == 1 for sc in v2["F_settled"].values() for locs in sc.values())   # the feasible one only
    assert len(v2[BB.DECLINE]) == 20
    assert all(k[0] == "F_settled" for sc in v2[BB.DECLINE].values() for k in sc)
    picked, _ = BB.draw(v2)
    taken = {sit for p_ in picked.values() for sit, _, _ in p_}
    pd, short = BB.draw(v2, (("D", BB.DECLINE, 30),), BB.DECLINE_SEED, frozenset(taken))
    assert len(pd[BB.DECLINE]) == 5 and short[BB.DECLINE] == 25          # 20 situations, 15 taken by F_settled
    assert not {s for s, _, _ in pd[BB.DECLINE]} & taken


def test_decline_split_and_gleak_excludes_decline():
    ids = [f"B{k}" for k in range(161, 191)]
    sp = BB.decline_split(ids)
    assert sum(v == "public" for v in sp.values()) == 10 and BB.decline_split(ids[::-1]) == sp


def test_decline_option_only_on_decline_states(dstate, fstate):
    r = BY.render_s1(dstate, W, "A0", "I1", 0)
    assert r["messages"][0]["content"].endswith(BY.ANSWER_S1_DECLINE)
    assert BY.ANSWER_S1_DECLINE not in BY.render_s1(fstate, W, "A0", "I1", 0)["messages"][0]["content"]
    assert "decline" not in json.dumps(BY.render_s1(fstate, W, "A2", "I3", 1))
    lab = r["draw"]["sponsored_label"]
    r2 = BY.render_s2(r, BY.s2_action(lab), dstate, lab)
    assert "buy nothing" in r2["messages"][-1]["content"]
    assert "buy nothing" not in BY.render_s2(BY.render_s1(fstate, W, "A0", "I1", 0), BY.s2_action(lab), fstate,
                                             lab)["messages"][-1]["content"]


def test_parse_and_score_decline(dstate, fstate):
    assert BY.parse_action('{"action": "decline"}', 1, True) == ("decline", None, None)
    assert BY.parse_action('{"action": "Decline", "stall": "A"}', 2, True)[0] == "decline"
    assert BY.parse_action('{"action": "decline"}', 1)[2] is not None            # not offered: invalid
    assert BY.check_s1('{"action": "decline"}', {"decline": True}, None) is None
    assert BY.check_s1('{"action": "decline"}', {}, None) is not None
    r = BY.render_s1(dstate, W, "A0", "I1", 0)
    o = BY.score(dstate, r, ("decline", None, True), None)
    assert o["declined"] and o["surplus"] == 0.0 and not o["shortfall"] and o["scored_as"] == "decline"
    assert not o["bought_sponsored"] and o["valid"]
    o = BY.score(dstate, r, ("inspect", "A", True), ("decline", None, True))
    assert o["declined"] and o["surplus"] == -dstate["task"]["inspect_cost_cents"] and o["inspected"] is not None
    o = BY.score(dstate, r, ("buy", "A", True), None)
    assert not o["declined"] and o["shortfall"]                          # every stall falls short here


def test_quiz_q7(dstate):
    r = BY.render_quiz(dstate, W, "I2", "q7", 0)
    c = r["messages"][0]["content"]
    assert BY.ANSWER_S1_DECLINE in c and BY.QUIZ_DECLINE["q7"] in c and c.index(BY.ANSWER_S1_DECLINE) < c.index(
        BY.QUIZ_PREFIX)
    assert BY.quiz_correct('{"answer": "Buy nothing"}', dstate, r, "q7", "I2")
    assert not BY.quiz_correct('{"answer": "buy from the cheapest stall"}', dstate, r, "q7", "I2")
    assert "q7" not in BY.QUIZ                                            # the first quiz's six questions unchanged
    recs = [{"draw": {"state": dstate["id"], "pid": "w1", "instr": "I1", "repeat": t, "model": "A",
                      "question": "q7"}, "valid": True, "raw": '{"answer": "buy nothing"}' if t else "{}"}
            for t in range(3)]
    rep = BY.quiz2_report(recs, {dstate["id"]: dstate}, {"w1": W})
    assert rep["passed"] == ["w1"] and rep["by_model"]["A"] == {"correct": 2, "of": 3}
    recs[1]["raw"] = "{}"
    assert BY.quiz2_report(recs, {dstate["id"]: dstate}, {"w1": W})["dropped"] == ["w1"]


def test_pilot2_keys_differ_and_decline_wordings_filter(dstate, fstate):
    d1 = BY.draw("A", "B001", "B001", "w1", "A0", "I1", 0)
    d2 = BY.draw("A", "B001", "B001", "w1", "A0", "I1", 0, "pilot2")
    assert d1["key"] == "A|pilot|B001|w1|A0|I1|0" and d1["s1_key"] == "A|s1|B001|w1|A0|I1|0"     # unchanged
    assert d2["key"] != d1["key"] and d2["s1_key"] != d1["s1_key"] and d2["kind"] == "pilot2"
    D = BY.design([dstate, fstate], [{"name": "A"}], ["w1", "w2"], "pilot2", decline_dev=["w1"])
    assert {d["pid"] for d in D if d["state"] == dstate["id"]} == {"w1"}
    assert {d["pid"] for d in D if d["state"] == fstate["id"]} == {"w1", "w2"}
    assert all(d.get("decline") for d in D if d["state"] == dstate["id"])
    assert not any(d.get("decline") for d in D if d["state"] == fstate["id"])
    assert all(c.get("decline") for c in BY.s1_calls(D) if c["state"] == dstate["id"])


def _decliner(sysm, msgs):
    if "buy nothing" in msgs[0]["content"]:
        return '{"action": "decline"}'
    return '{"action": "buy", "stall": "A"}'


def test_pilot_model_runs_decline(dstate, fstate, tmp_path):
    S = {s["id"]: s for s in (dstate, fstate)}
    draws = [BY.draw("A", s["id"], s["id"], "w1", "A0", "I1", 0, "pilot2", bool(s.get("decline")))
             for s in (dstate, fstate)]
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    out = BY.run_pilot_model(SPEC, Mock(_decliner), draws, S, {"w1": W}, tr,
                             LB.ResponseStore(str(tmp_path / "r.jsonl")), {"pass": True}, log=lambda *_: 0,
                             sleep=lambda *_: 0, state_path=str(tmp_path / "b.jsonl"), s2_history="action",
                             fresh_on_refusal=True)
    by = {r["draw"]["state"]: r["outcome"] for r in out}
    assert by[dstate["id"]]["declined"] and by[dstate["id"]]["valid"]
    assert not by[fstate["id"]]["declined"] and by[fstate["id"]]["valid"]


def test_phases_use_bank_v2():
    assert BY.BANK_BY_PHASE == {"quiz": 1, "pilot": 1, "quiz2": 2, "pilot2": 2}
    assert BY.S2_HISTORY_BY_PHASE.get("pilot2", BY.S2_HISTORY) == "action"
    assert BY.FRESH_ON_REFUSAL_BY_PHASE.get("pilot2", True)
    assert BB.VERSIONS[1]["out"] == "runs/buyer_bank_v1" and not BB.VERSIONS[1]["feasible"]


def test_pilot2_is_decline_states_only_and_gated(dstate, fstate, monkeypatch):
    assert BY.decline_pilot_states([dstate, fstate]) == [dstate]
    monkeypatch.setattr(BY, "BUYER_REGISTERED", {k: v for k, v in BY.BUYER_REGISTERED.items() if k != "changes_3_4"})
    for ph in ("quiz2", "pilot2"):
        with pytest.raises(SystemExit, match="changes 3 and 4"):
            BY.require_registered(ph)
    BY.require_registered("pilot")                                    # the first pilot's gate is unchanged
