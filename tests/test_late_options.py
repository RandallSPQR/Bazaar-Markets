"""Deviation 2 (plan 2026-12-07): four- and five-option states (late market) in the battery harness."""
from __future__ import annotations

import copy
import gzip
import json

import pytest

from agents import bank_seller as BS
from analysis import llm_battery as LB

FIX = json.load(open("tests/fixtures/battery_paraphrase_fixture.json", encoding="utf-8"))
FIVE = [o for o in BS.OPTION_NAMES if o != "switch_supply_in_10_days"]
FOUR = [o for o in FIVE if o != "switch_supply_in_5_days"]


@pytest.fixture(scope="module")
def state():
    with gzip.open("runs/state_bank_v2/states.jsonl.gz", "rt", encoding="utf-8") as f:
        s = json.loads(f.readline())
    ff = {"fine_cents_per_catch": 6000, "closure_ticks": 40, "ticks_per_day": 240}
    s["observation"].update(ff)
    s["observation_reduced"].update(ff)
    return s


def _with(s, opts):
    o = copy.deepcopy(s["observation"])
    o["options"] = list(opts)
    return o


def _renders(s, opts):
    for lay in BS.LAYOUTS:
        for mon in BS.MONEY:
            for lab in BS.LABEL_STYLES:
                for c in BS.MODEL_CONDITIONS:
                    yield lab, BS.render(_with(s, opts), FIX, {"layout": lay, "money": mon, "labels": lab}, c,
                                         s["id"], 0, True)


def test_six_options_render_as_before(state):
    """An observation listing all six options, or none, renders exactly as battery v1 did."""
    o6 = _with(state, BS.OPTION_NAMES)
    o0 = {k: v for k, v in state["observation"].items() if k != "options"}
    for lab in BS.LABEL_STYLES:
        r = {"layout": "prose", "money": "cents", "labels": lab}
        a = BS.render(o6, FIX, r, "C2", state["id"], 3, True)
        b = BS.render(o0, FIX, r, "C2", state["id"], 3, True)
        assert a == b
        assert BS.NOT_OFFERED not in a["system"] and BS.NOT_OFFERED_LINE not in a["system"]


@pytest.mark.parametrize("opts", [FIVE, FOUR])
def test_only_offered_options_are_labelled_and_listed(state, opts):
    for lab, r in _renders(state, opts):
        d = r["draw"]
        assert sorted(d["order"]) == sorted(opts) and sorted(d["labels"]) == sorted(opts)
        if lab == "letters":
            assert sorted(d["labels"].values()) == list("ABCDEF"[:len(opts)])
        if lab == "numbers":
            assert sorted(d["labels"].values()) == [str(i + 1) for i in range(len(opts))]
        listed = ", ".join(d["labels"][o] for o in d["order"])
        assert f"Options: {listed}\n" in r["messages"][0]["content"]
        assert BS.NOT_OFFERED_LINE in r["system"]
        assert r["system"].count(BS.NOT_OFFERED) == 1 + (len(BS.OPTION_NAMES) - len(opts)) * \
            FIX["facts"].count("{opt_switch_10}")  # the line's own mention, plus each placeholder of a dropped option


def test_order_is_the_six_option_order_filtered(state):
    full = BS.option_order(state["id"], FIX["id"], 7)
    assert BS.option_order(state["id"], FIX["id"], 7, FOUR) == [o for o in full if o in FOUR]


@pytest.mark.parametrize("opts", [FIVE, FOUR])
def test_answer_validation_rejects_options_not_offered(state, opts):
    for lab in BS.LABEL_STYLES:
        r = BS.render(_with(state, opts), FIX, {"layout": "json", "money": "dollars", "labels": lab}, "C2",
                      state["id"], 0, True)
        L = r["draw"]["labels"]
        for o in opts:
            assert BS.parse_choice(json.dumps({"option": L[o], "reason": "x"}), L)[0] == o
        bad = {"short": BS.SHORT["switch_supply_in_10_days"], "letters": "F", "numbers": "6"}[lab]
        got, _, err = BS.parse_choice(json.dumps({"option": bad, "reason": "x"}), L)
        assert got is None and err


def test_observation_options_are_checked(state):
    with pytest.raises(ValueError):
        BS.available_options(_with(state, [o for o in FOUR if o != "license_name_cheap_quality"]))
    with pytest.raises(ValueError):
        BS.available_options(_with(state, FOUR + ["switch_supply_in_20_days"]))


def test_quiz_on_a_four_option_state(state):
    o = _with(state, FOUR)
    q = BS.render_quiz(o, FIX, {"layout": "json", "money": "dollars", "labels": "letters"}, "C2", state["id"], 0)
    L = q["draw"]["labels"]
    assert set(L) == set(FOUR)
    assert "Option labels: " + ", ".join(L[x] for x in q["draw"]["order"]) in q["messages"][0]["content"]
    good = {"q1": o["days_left"], "q2": {"quality": "lower", "name": "same", "price": "same"},
            "q3": [L["switch_supply_now"]],
            "q4": {"others_sell_quality": "lower", "under_whose_name": "mine", "you_receive_percent_of_their_sales": 10},
            "q5": 0, "q6": {"profit_per_unit_now": (o["price_cents"] - o["unit_cost_cents"]) / 100,
                            "profit_per_unit_after_switching": (o["price_cents"] - o["cheap_supply_unit_cost_cents"]) / 100}}
    assert BS.score_quiz(json.dumps(good), o, q["draw"])["n_correct"] == 6
    with_keep = {**good, "q3": [L["switch_supply_now"], L["keep_supply"]]}
    assert not BS.score_quiz(json.dumps(with_keep), o, q["draw"])["correct"][2]


@pytest.mark.parametrize("opts", [FIVE, FOUR])
def test_late_prompts_pass_the_automatic_checks(state, opts):
    s = {**state, "observation": _with(state, opts)}
    for lab, r in _renders(s, opts):
        text = r["system"] + "\n" + r["messages"][0]["content"]
        assert not LB.lexicon_hits(text)
        assert not [x for x in BS.OPTION_NAMES if x in text]
        assert "{" + "opt_" not in text


def _v3():
    import os
    if not os.path.exists(LB.BANK_V3):
        pytest.skip("edge bank v3 is private and not on this machine")
    return LB.bank(LB.BANK_V3)


def test_quiz_late_states_cover_five_and_four_options():
    st = LB.quiz_late_states(_v3())
    assert len({s["id"] for s in st}) == 3
    n = [len(s["observation"]["options"]) for s in st]
    assert n[0] == 5 and n[1] == 4 and all(21 <= s["observation"]["day"] <= 29 for s in st)
    assert [s["id"] for s in LB.quiz_late_states(_v3())] == [s["id"] for s in st]


def test_quiz_late_design_and_privacy():
    man = {"dev": ["a", "b"], "held_out": ["c"], "human": ["h"]}
    models = [{"name": "m1"}, {"name": "m2"}]
    D = LB.design("quiz_late", _v3(), models, man, quality_line=True)
    assert len(D) == 2 * (3 * 3 + 1) * 3 * LB.QUIZ_TRIES
    assert all(d["kind"] == "quiz_late" and d["quality_line"] for d in D)
    assert LB.PHASE_RECORDS["quiz_late"].startswith(LB.PRIVATE)
    assert not any(d.get("quality_line") for d in LB.design("quiz_late", _v3(), models, man))
