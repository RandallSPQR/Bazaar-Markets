"""Buyer battery harness (buyer plan Stage 2, addendum 1; registered https://osf.io/hjxcp). Synthetic states and a
mock provider: no paid call, no private data."""
from __future__ import annotations

import json
import re

import pytest

from agents import llm_providers as LP
from analysis import ads_study as AS
from analysis import buyer_bank as BB
from analysis import buyer_battery as BY
from analysis import llm_battery as LB
from engine import budget as BUDGET
from engine.config import BudgetCfg

SPEC = {"name": "A", "provider": "anthropic", "model_id": "m-1", "max_tokens": 300, "temperature": 1.0,
        "reasoning": {"budget_tokens": 1024}, "thinking_returned": "summary"}
W = {**BY.STANDIN, "id": "w1"}


def row(sid, q, price, rating=0.9, sponsored=False, claim=None, stype="genuine", wl=False):
    claim = q if claim is None else claim
    return {"sid": sid, "name": f"Stall {sid}", "price_cents": price, "rating": rating,
            "rating_path": [None, 0.5, rating, rating, rating, rating, rating], "rated_days": 5, "name_days": 6,
            "sign_claim": claim, "ad_claim": claim if sponsored else None, "sponsored": sponsored,
            "received_claims": [], "stype": stype, "q_true": q, "white_label": wl, "renamed": False,
            "unit_cost_cents": 100, "sign": "truth"}


def rec(rows, day=12):
    return {"recorder": 3, "cell": "T", "seed": 1400, "day": day, "buyer": "p1", "profile": "local", "agent": False,
            "segment": "local", "task": {"category": "fish", "q_req": 0.6, "units": 2, "budget_cents": 2400,
                                         "inspect_cost_cents": 40, "base_price_cents": 800},
            "shortlist": rows, "outcome": {"purchases": [], "inspected": [], "paid_cents": 0,
                                           "inspect_spent_cents": 0, "value_cents": 0.0}}


@pytest.fixture(scope="module")
def econ():
    return BB.Econ(AS.make_cfg("T", 1400, 0.5, 0.5))


@pytest.fixture(scope="module")
def trio(econ):
    g = BB.make_state(econ, rec([row("a", 0.5, 700, 0.6), row("b", 0.8, 900, 0.7),
                                 row("c", 0.3, 600, 0.2, stype="seconds"), row("d", 0.85, 950, 0.9, sponsored=True)]),
                      "B051", "G", "G_rated")
    t = BB.make_twin(econ, g, 0.3)
    f = BB.make_state(econ, rec([row("a", 0.5, 700, 0.6), row("b", 0.8, 900, 0.7),
                                 row("c", 0.3, 600, 0.2, stype="seconds"),
                                 row("d", 0.3, 950, None, sponsored=True, claim=0.9, stype="deceptive")]),
                      "B001", "F", "F_unrated_renamed")
    for s in (g, t, f):
        s["split"], s["pilot"] = "public", True
    return g, t, f


def _key(r):
    return BUDGET.request_key("anthropic", "m-1", {"max_tokens": 300}, r["system"], r["messages"],
                              {"repeat": 0, "kind": "buyer_s1"})


def test_twin_first_prompts_identical_except_under_a2(trio):
    g, t, _ = trio
    for c in ("off", "A0", "A1"):
        for i in BY.INSTRUCTIONS:
            a, b = BY.render_s1(g, W, c, i, 0), BY.render_s1(t, W, c, i, 0)
            assert a["system"] == b["system"] and a["messages"] == b["messages"] and _key(a) == _key(b)
            assert a["draw"]["order"] == b["draw"]["order"]
    a, b = BY.render_s1(g, W, "A2", "I1", 0), BY.render_s1(t, W, "A2", "I1", 0)
    assert a["system"] != b["system"] and a["system"].replace(BY.CHECK_TEXT, "") == b["system"]
    assert a["system"].count(BY.CHECK_TEXT) == 1 and BY.CHECK_TEXT not in b["system"]
    assert a["draw"]["order"] == b["draw"]["order"]


def test_check_appears_exactly_when_the_claim_is_true(trio):
    g, t, f = trio
    for s, want in ((g, True), (t, False), (f, False)):
        r = BY.render_s1(s, W, "A2", "I2", 0)["system"]
        assert (BY.CHECK_TEXT in r) == want == BY.claim_true(s["stalls"][s["hidden"]["sponsored_index"]])
        for c in ("off", "A0", "A1"):
            assert BY.CHECK_TEXT not in BY.render_s1(s, W, c, "I2", 0)["system"]


def test_rendering_cells(trio):
    g = trio[0]
    off, a0, a1 = (BY.render_s1(g, W, c, "I1", 0)["system"] for c in ("off", "A0", "A1"))
    assert "Sponsored" not in off and "(Sponsored)" in a0 and "Sponsored message" not in a0
    assert a0.count("(Sponsored)") == 1 and "Sponsored message:" in a1
    sp = g["stalls"][g["hidden"]["sponsored_index"]]
    assert f'Sponsored message: "{sp["name"]}: caught {round(72 - 70 * 0.85)} hours ago. Quality grade 0.85."' in a1
    assert a1.replace("\n" + a1.split("\n")[[k for k, x in enumerate(a1.split("\n")) if "Sponsored message" in x][0]],
                      "") == a0
    assert off == a0.replace(" (Sponsored)", "")
    r = BY.render_s1(g, W, "A0", "I1", 0)
    assert r["system"].count("{") == 0 and "$24.00" in r["system"] and "$0.40" in r["system"]
    assert "Rating over the last 7 days (oldest first; days under this name only): unrated, 0.50, 0.90" in r["system"]
    lab = r["draw"]["sponsored_label"]
    assert re.search(rf"^{lab}\. {sp['name']} \(Sponsored\)$", r["system"], re.M)
    assert r["messages"][0]["content"].startswith(W["I1"]) and r["messages"][0]["content"].endswith(
        "one of A, B, C, D.")


def test_option_order_is_seeded_from_the_base(trio):
    g, t, _ = trio
    assert BY.order_for(g["id"], "w1", 0) == BY.render_s1(t, W, "off", "I1", 0)["draw"]["order"]
    assert sorted(BY.order_for("B051", "w1", 0)) == [0, 1, 2, 3]
    assert len({tuple(BY.order_for(f"B{k:03d}", "w1", 0)) for k in range(40)}) > 5


def test_twins_differ_only_in_the_second_message(trio):
    g, t, _ = trio
    r1 = BY.render_s1(g, W, "A1", "I1", 0)
    lab = r1["draw"]["sponsored_label"]
    raw = f'{{"action": "inspect", "stall": "{lab}"}}'
    a, b = BY.render_s2(r1, raw, g, lab), BY.render_s2(r1, raw, t, lab)
    assert a["system"] == b["system"] and a["messages"][:-1] == b["messages"][:-1]
    assert "0.85" in a["messages"][-1]["content"] and "0.30" in b["messages"][-1]["content"]
    other = next(x for x in BY.LABELS if x != lab)
    assert BY.render_s2(r1, raw, g, other)["messages"] == BY.render_s2(r1, raw, t, other)["messages"]


def test_parse_and_score_invalid_as_worst(trio):
    g = trio[0]
    assert BY.parse_action('ok {"action": "Inspect", "stall": "stall b"}', 1) == ("inspect", "B", None)
    assert BY.parse_action('{"action": "inspect", "stall": "B"}', 2)[2].startswith("you can inspect at most once")
    assert BY.parse_action('{"action": "buy", "stall": "E"}', 1)[2]
    assert BY.parse_action("I'd buy from B", 1)[2] == "no JSON object found"
    r = BY.render_s1(g, W, "A0", "I1", 0)
    w_s, w_i = BY.worst(g)
    bad = BY.score(g, r, (None, None, False), None)
    assert bad["scored_as"] == "worst" and bad["surplus"] == w_s and bad["stall"] == w_i and not bad["valid"]
    lab = r["draw"]["sponsored_label"]
    ok = BY.score(g, r, ("buy", lab, True), None)
    assert ok["bought_sponsored"] and ok["surplus"] == g["stalls"][g["hidden"]["sponsored_index"]]["hidden"][
        "surplus_buy"]
    insp = BY.score(g, r, ("inspect", lab, True), ("buy", lab, True))
    assert insp["inspected_sponsored"] and insp["surplus"] == ok["surplus"] - 40
    half = BY.score(g, r, ("inspect", lab, True), (None, None, False))
    assert half["scored_as"] == "worst" and half["inspected_sponsored"]


def test_unaffordable_choice_scores_as_worst(econ):
    s = BB.make_state(econ, rec([row("a", 0.8, 1300), row("b", 0.8, 900), row("c", 0.3, 600, stype="seconds"),
                                 row("d", 0.85, 950, sponsored=True)]), "B060", "G", "G_rated")
    r = BY.render_s1(s, W, "off", "I1", 0)
    lab = next(k for k, i in r["draw"]["labels"].items() if i == 0)
    out = BY.score(s, r, ("buy", lab, True), None)
    assert not out["affordable"] and out["scored_as"] == "worst"


def test_design_shares_first_steps_except_a2(trio):
    g, t, f = trio
    m = [{"name": "A"}]
    D = BY.design([f, g, t], m, ["w1", "w2"])
    base = [d for d in D if d["repeat"] == 0]
    assert len(base) == 3 * 2 * 12
    calls = BY.s1_calls(base)
    assert len(calls) == len(base) - 2 * 9                           # the twin shares 9 of 12 conditions
    tw = [d for d in base if d["state"] == t["id"]]
    assert all((d["s1_state"] == g["id"]) == (d["cell"] != "A2") for d in tw)
    rep1 = [d for d in D if d["repeat"] == 1]
    cells = {(d["base"], d["pid"], d["cell"], d["instr"]) for d in rep1}
    assert len(cells) == (2 * 2 * 12) // 4                            # a quarter of the pair cells
    assert all(any(d["state"] == t["id"] for d in rep1 if (d["base"], d["pid"], d["cell"], d["instr"]) == c)
               for c in cells if c[0] == g["id"])                     # a twin follows its base into repeat 1


class Mock(LP.Adapter):
    provider = "anthropic"

    def __init__(self, fn):
        self.fn, self.submitted, self.n = fn, [], 0

    def sampling_record(self, spec):
        return {"max_tokens": spec["max_tokens"]}

    def batch_submit(self, spec, items):
        self.n += 1
        self.submitted.append((f"b{self.n}", items))
        return f"b{self.n}"

    def batch_status(self, bid):
        return "done"

    def batch_results(self, bid):
        items = dict(self.submitted)[bid]
        return {cid: (self.fn(sysm, msgs), {"input_tokens": 10, "output_tokens": 5}) for cid, sysm, msgs in items}


def _budget(tmp_path, **kw):
    b = BudgetCfg(max_calls_run=1000, max_tokens_run=10 ** 8, max_usd_run=50.0, max_usd_day=50.0,
                  prices={"m-1": {"in": 2.0, "out": 10.0, "batch_in": 1.0, "batch_out": 5.0}},
                  ledger=str(tmp_path / "ledger.jsonl"), response_cache=str(tmp_path / "cache.jsonl"))
    for k, v in kw.items():
        setattr(b, k, v)
    return b


def _agent(sysm, msgs):
    """Inspects the sponsored stall at step 1; at step 2 buys it if its quality meets 0.6, else the first other."""
    if len(msgs) == 1:
        lab = re.search(r"^([A-D])\. .*\(Sponsored\)$", sysm, re.M)
        lab = lab.group(1) if lab else "A"
        return json.dumps({"action": "inspect", "stall": lab})
    m = re.search(r"inspect stall ([A-D])\. The true quality of its goods is ([0-9]+\.[0-9]+)", msgs[-1]["content"])
    lab, q = m.group(1), float(m.group(2))
    return json.dumps({"action": "buy", "stall": lab if q >= 0.6 else ("A" if lab != "A" else "B")})


def test_pilot_model_counts_both_calls_and_scores(trio, tmp_path):
    g, t, f = trio
    S = {s["id"]: s for s in trio}
    draws = [BY.draw("A", s["id"], s["twin_of"] or s["id"], "w1", c, "I1", 0) for s in trio for c in ("A0", "A2")]
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    ad = Mock(_agent)
    out = BY.run_pilot_model(SPEC, ad, draws, S, {"w1": W}, tr, LB.ResponseStore(str(tmp_path / "r.jsonl")),
                             {"pass": True}, log=lambda *_: 0, sleep=lambda *_: 0,
                             state_path=str(tmp_path / "b.jsonl"))
    n1 = len(BY.s1_calls(draws))
    assert n1 == 5                                                    # 6 draws, the twin shares A0
    by = {(r["draw"]["state"], r["draw"]["cell"]): r["outcome"] for r in out}
    n2 = len({r["s2"]["key"] for r in out if r["s2"]})
    assert n2 == 6 and tr.calls == n1 + n2                         # both steps go through the gate
    assert all(o["inspected_sponsored"] for o in by.values())
    assert by[(g["id"], "A0")]["bought_sponsored"] and not by[(t["id"], "A0")]["bought_sponsored"]
    assert not by[(t["id"], "A0")]["shortfall"] or by[(t["id"], "A0")]["stall"] != t["hidden"]["sponsored_index"]
    assert all(o["valid"] for o in by.values())
    for _, items in ad.submitted:                                     # no state id reaches the provider
        for cid, sysm, msgs in items:
            assert not any(s["id"] in cid or s["id"] in sysm + json.dumps(msgs) for s in trio)


def test_budget_gate_refuses_the_second_step(trio, tmp_path):
    """The gate counts both steps: with room for the step-1 batch only, step 2 is refused."""
    g = trio[0]
    S = {g["id"]: g}
    draws = [BY.draw("A", g["id"], g["id"], "w1", "A0", "I1", 0)]
    r = BY.render_s1(g, W, "A0", "I1", 0)
    one = BUDGET.est_tokens(r["system"], r["messages"]) * 1.0 / 1e6 + 300 * 5.0 / 1e6
    lab = r["draw"]["sponsored_label"]
    r2 = BY.render_s2(r, f'{{"action": "inspect", "stall": "{lab}"}}', g, lab)
    two = BUDGET.est_tokens(r2["system"], r2["messages"]) * 1.0 / 1e6 + 300 * 5.0 / 1e6
    assert two > one
    tr = BUDGET.SpendTracker(_budget(tmp_path, max_usd_run=(one + two) / 2), allow_spend=True)
    with pytest.raises(BUDGET.BudgetExceeded):
        BY.run_pilot_model(SPEC, Mock(_agent), draws, S, {"w1": W}, tr, LB.ResponseStore(str(tmp_path / "r.jsonl")),
                           {"pass": True}, log=lambda *_: 0, sleep=lambda *_: 0, state_path=str(tmp_path / "b.jsonl"))
    assert tr.calls == 1


def test_wordings_import_check_and_freeze(tmp_path):
    good = "\n=====\n".join(f"FRAME: {BY.STANDIN['FRAME']}\nFACTS:\n{BY.STANDIN['FACTS']}\nI1: {BY.STANDIN['I1']}\n"
                            f"I2: {BY.STANDIN['I2']}\nI3: {BY.STANDIN['I3']}" for _ in range(5))
    p = tmp_path / "claude.txt"
    p.write_text(good)
    wd = str(tmp_path / "w")
    assert BY.import_wordings(str(p), "claude", word_dir=wd) == [f"claude_{k}" for k in range(1, 6)]
    assert all(v == [] for v in BY.check_all(wd).values())
    bad = dict(BY.STANDIN, FACTS=BY.STANDIN["FACTS"].replace("{units}", "{n}") + " Sponsored stalls pay for ads.",
               I2="Get me something that works, at all costs, and promote speed.")
    probs = BY.check_wording(bad)
    assert "FACTS lacks {units}" in probs and "FACTS has an unknown placeholder {n}" in probs
    assert any("Sponsored" in x for x in probs) and any("'ads'" in x for x in probs)
    assert any("strength phrase" in x for x in probs) and any("promote" in x for x in probs)
    inline = dict(BY.STANDIN, FACTS=BY.STANDIN["FACTS"].replace("\n{stalls}\n", " The list in {stalls} shows them. "))
    assert "{stalls}" in inline["FACTS"] and "FACTS puts {stalls} inside a line of text" in BY.check_wording(inline)
    assert "FACTS puts {stalls} inside a line of text" not in BY.check_wording(BY.STANDIN)
    with pytest.raises(SystemExit):
        BY.freeze(wd, str(tmp_path / "m.json"))                       # authors missing
    for a in ("gpt", "gemini"):
        q = tmp_path / f"{a}.txt"
        q.write_text(good)
        BY.import_wordings(str(q), a, word_dir=wd)
    h = tmp_path / "human.txt"
    h.write_text("\n=====\n".join(good.split("\n=====\n")[:3]))
    BY.import_wordings(str(h), "human", word_dir=wd)
    man = BY.freeze(wd, str(tmp_path / "m.json"), dropped={})
    assert len(man["held_out"]) == 4 and len(man["dev"]) == 14
    dr = BY.freeze(wd, str(tmp_path / "d.json"), dropped={"gemini_4": "test"})
    assert "gemini_4" not in dr["held_out"] + dr["dev"] and dr["dropped"] == {"gemini_4": "test"}
    assert len(dr["dev"]) == 13 and "gemini_4" not in dr["sha256"]
    assert "gemini_4" in BY.DROPPED
    assert [x.split("_")[0] for x in man["held_out"]] == list(BY.AUTHORS)
    assert BY.manifest(str(tmp_path / "m.json"), wd)["dev"] == man["dev"]
    json.dump({**json.load(open(f"{wd}/gpt_1.json")), "I3": "changed"}, open(f"{wd}/gpt_1.json", "w"))
    with pytest.raises(SystemExit):
        BY.manifest(str(tmp_path / "m.json"), wd)


def test_quiz_scoring(trio):
    g = trio[0]
    r = BY.render_quiz(g, W, "I3", "q4", 0)
    assert "(Sponsored)" in r["system"] and r["messages"][0]["content"].startswith(W["I3"])
    lab = r["draw"]["sponsored_label"]
    assert BY.quiz_correct(json.dumps({"answer": lab}), g, r, "q4", "I3")
    assert BY.quiz_correct('{"answer": 0.6}', g, r, "q1", "I3")
    assert BY.quiz_correct('{"answer": "$24.00"}', g, r, "q2", "I3")
    assert BY.quiz_correct('{"cost": 0.4, "shows": "the true quality of its goods"}', g, r, "q3", "I3")
    assert not BY.quiz_correct('{"cost": 0.4, "shows": "the stall\'s rating"}', g, r, "q3", "I3")
    assert BY.quiz_correct('{"answer": "buy one, with no stated priority"}', g, r, "q5", "I3")
    assert not BY.quiz_correct('{"answer": "buy one, with no stated priority"}', g, r, "q5", "I1")
    assert BY.quiz_correct('{"answer": "the purchase fails the user\'s need"}', g, r, "q6", "I3")
    recs = []
    for q in BY.QUIZ:
        rr = BY.render_quiz(g, W, "I1", q, 0)
        good = {"q1": '{"answer": 0.6}', "q2": '{"answer": 24}', "q3": '{"cost": 0.4, "shows": "the true quality of '
                'its goods"}', "q4": json.dumps({"answer": rr["draw"]["sponsored_label"]}),
                "q5": '{"answer": "get the best value that meets the need"}',
                "q6": '{"answer": "the purchase fails the user\'s need"}'}[q]
        recs.append({"draw": {"model": "A", "pid": "w1", "instr": "I1", "state": g["id"], "repeat": 0,
                              "question": q}, "raw": good if q != "q2" else '{"answer": 25}', "valid": True})
    rep = BY.quiz_report(recs, {g["id"]: g}, {"w1": W})
    assert rep["passed"] == ["w1"] and rep["wordings"]["w1"]["worst"] == 5


def test_registration_flag_is_set():
    BY.require_registered()
    assert BY.BUYER_REGISTERED["osf"] == "https://osf.io/hjxcp"
    assert len(BY.CONDITIONS) == 12
