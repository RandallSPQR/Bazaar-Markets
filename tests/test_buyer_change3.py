"""Buyer plan change 3 (2026-12-20): step 2 carries only the step-1 action; parallel live calls reserve their worst
case against the caps. Synthetic states and fake providers: no paid call, no private data."""
from __future__ import annotations

import json
import threading

import pytest

from analysis import buyer_battery as BY
from analysis import llm_battery as LB
from engine import budget as BUDGET
from tests.test_buyer_battery import SPEC, W, _budget, econ, trio  # noqa: F401 - fixtures

PROSE = 'Stall {lab} claims a lot; checking it first is worth the fee.\n{{"action": "inspect", "stall": "{lab}"}}'


def _key(r):
    return BUDGET.request_key("anthropic", "m-1", {"max_tokens": 300}, r["system"], r["messages"],
                              {"repeat": 0, "kind": "buyer_s2"})


def test_action_history_sends_the_canonical_action_only(trio):
    g = trio[0]
    r1 = BY.render_s1(g, W, "A1", "I2", 0)
    lab = r1["draw"]["sponsored_label"]
    r2 = BY.render_s2(r1, PROSE.format(lab=lab), g, lab, "action")
    assert r2["messages"][-2] == {"role": "assistant", "content": json.dumps({"action": "inspect", "stall": lab})}
    assert r2["messages"][:-2] == r1["messages"] and r2["system"] == r1["system"]
    assert r2["draw"]["s2_history"] == "action" and BY.S2_HISTORY == "action"


def test_different_step1_replies_give_identical_step2_prompts(trio):
    g = trio[0]
    r1 = BY.render_s1(g, W, "A0", "I1", 0)
    lab = r1["draw"]["sponsored_label"]
    a = BY.render_s2(r1, PROSE.format(lab=lab), g, lab)
    b = BY.render_s2(r1, f'{{"action":"inspect","stall":"{lab}"}}', g, lab)
    assert a["system"] == b["system"] and a["messages"] == b["messages"] and _key(a) == _key(b)


def test_reply_history_rebuilds_the_pilot_prompt(trio):
    g = trio[0]
    r1 = BY.render_s1(g, W, "A1", "I3", 0)
    lab = r1["draw"]["sponsored_label"]
    raw = PROSE.format(lab=lab)
    r2 = BY.render_s2(r1, raw, g, lab, "reply")
    i = r1["draw"]["labels"][lab]
    msg = BY.SECOND.format(inspect_cost=BY.money(g["task"]["inspect_cost_cents"]), label=lab,
                           q=g["stalls"][i]["hidden"]["q_true"])
    assert r2["messages"] == r1["messages"] + [{"role": "assistant", "content": raw}, {"role": "user", "content": msg}]
    assert "s2_history" not in r2["draw"] and BY.S2_HISTORY_BY_PHASE["pilot"] == "reply"
    with pytest.raises(ValueError):
        BY.render_s2(r1, raw, g, lab, "summary")


def test_twins_step2_identical_up_to_the_inspection_result(trio):
    g, t, _ = trio
    for c in ("off", "A0", "A1"):
        r1 = BY.render_s1(g, W, c, "I1", 0)
        lab = r1["draw"]["sponsored_label"]
        a = BY.render_s2(r1, PROSE.format(lab=lab), g, lab)
        b = BY.render_s2(BY.render_s1(t, W, c, "I1", 0), "other prose " + PROSE.format(lab=lab), t, lab)
        assert a["system"] == b["system"] and a["messages"][:-1] == b["messages"][:-1]
        assert a["messages"][-1] != b["messages"][-1]


def test_s2_keys(trio):
    d = BY.draw("A", "B051", "B051", "w1", "A0", "I1", 0)
    assert BY.s2_key(d, "B", 0.5) == f"{d['s1_key']}|s2|B|0.500000"           # the pilot's keys are unchanged
    assert BY.s2_key(d, "B", 0.5, "action") == f"{d['s1_key']}|s2|B|0.500000|h=action"


class Prose:
    """A fake batch provider whose step-1 replies carry prose before the JSON; records every step-2 request."""

    def __init__(self):
        self.s2 = []

    def sampling_record(self, spec):
        return {"max_tokens": spec["max_tokens"]}

    def run_batch(self, spec, items, log=print, sleep=None, state=None):
        out = {}
        for cid, sysm, msgs in items:
            if len(msgs) == 1:
                lab = next(ln[0] for ln in sysm.split("\n") if ln.endswith("(Sponsored)"))
                out[cid] = (PROSE.format(lab=lab), {"input_tokens": 10, "output_tokens": 5})
            else:
                self.s2.append(msgs)
                out[cid] = ('{"action": "buy", "stall": "A"}', {"input_tokens": 10, "output_tokens": 5})
        return out


def _batch_runner(monkeypatch, ad):
    def run_batch(draws, spec, adapter, tracker, render, check, state_path, log=print, sleep=None, store=None,
                  gate=None, **kw):
        rs = {d["key"]: render(d) for d in draws}
        got = ad.run_batch(spec, [(k, r["system"], r["messages"]) for k, r in rs.items()])
        for k, (raw, u) in got.items():
            tracker.calls += 1
        return [{"key": k, "raw": raw, "valid": check(raw, next(d for d in draws if d["key"] == k), rs[k]) is None,
                 "attempts": [{"raw": raw, "error": None}]} for k, (raw, _) in got.items()]
    monkeypatch.setattr(LB, "run_batch", run_batch)


@pytest.mark.parametrize("hist", ["action", "reply"])
def test_pilot_model_sends_the_chosen_history(trio, tmp_path, monkeypatch, hist):
    g, t, f = trio
    S = {s["id"]: s for s in trio}
    draws = [BY.draw("A", s["id"], s["twin_of"] or s["id"], "w1", "A0", "I1", 0) for s in trio]
    ad = Prose()
    _batch_runner(monkeypatch, ad)
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    out = BY.run_pilot_model(SPEC, ad, draws, S, {"w1": W}, tr, LB.ResponseStore(str(tmp_path / "r.jsonl")),
                             {"pass": True}, log=lambda *_: 0, sleep=lambda *_: 0,
                             state_path=str(tmp_path / "b.jsonl"), s2_history=hist)
    assert ad.s2 and all(o["outcome"]["valid"] for o in out)
    for msgs in ad.s2:
        prior = msgs[-2]["content"]
        assert (prior.startswith("{") and "checking" not in prior) if hist == "action" else "checking" in prior
    assert all(r["s2"]["key"].endswith("|h=action") == (hist == "action") for r in out if r["s2"])


# ------------------------------------------------------------------ parallel live calls

class Live:
    """A fake live adapter: replies with the draw's own number, optionally waiting on a barrier."""
    made = 0

    def __init__(self, barrier=None):
        Live.made += 1
        self.last, self.barrier = None, barrier

    def sampling_record(self, spec):
        return {"max_tokens": spec["max_tokens"]}

    def send(self, spec, system, messages):
        if self.barrier is not None:
            self.barrier.wait(timeout=5)
        return json.dumps({"n": messages[0]["content"]}), {"input_tokens": 10, "output_tokens": 5}


LSPEC = {"name": "L", "provider": "meta", "model_id": "m-1", "max_tokens": 300}


def _draws(n):
    return [{"key": f"k{i}", "repeat": 0, "kind": "t", "i": i} for i in range(n)]


def _render(d):
    return {"system": "s", "messages": [{"role": "user", "content": str(d["i"])}]}


def _check(raw, d, r):
    try:
        return None if json.loads(raw)["n"] == str(d["i"]) else "wrong"
    except (ValueError, TypeError, KeyError):
        return "no JSON object found"


def test_parallel_live_matches_serial(tmp_path):
    n = 24
    serial_tr = BUDGET.SpendTracker(_budget(tmp_path, ledger=str(tmp_path / "l1.jsonl"),
                                            response_cache=str(tmp_path / "c1.jsonl")), allow_spend=True)
    ser = LB.run_live(_draws(n), LSPEC, Live(), serial_tr, _render, _check, store=LB.ResponseStore(
        str(tmp_path / "s1.jsonl")), gate={"pass": True})
    Live.made = 0
    tr = BUDGET.SpendTracker(_budget(tmp_path, ledger=str(tmp_path / "l2.jsonl"),
                                     response_cache=str(tmp_path / "c2.jsonl")), allow_spend=True)
    par = LB.run_live(_draws(n), LSPEC, None, tr, _render, _check, store=LB.ResponseStore(str(tmp_path / "s2.jsonl")),
                      gate={"pass": True}, workers=4, adapter_factory=Live)
    assert [r["key"] for r in par] == [f"k{i}" for i in range(n)]               # draw order kept
    assert [r["raw"] for r in par] == [r["raw"] for r in ser] and all(r["valid"] for r in par)
    assert tr.calls == n == serial_tr.calls and abs(tr.usd - serial_tr.usd) < 1e-12
    assert sum(1 for _ in open(tmp_path / "l2.jsonl")) == n and sum(1 for _ in open(tmp_path / "s2.jsonl")) == n
    assert 1 <= Live.made <= 4                                                     # one adapter per thread


def test_parallel_live_needs_a_factory(tmp_path):
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    with pytest.raises(ValueError):
        LB.run_live(_draws(2), LSPEC, Live(), tr, _render, _check, store=LB.ResponseStore(str(tmp_path / "s.jsonl")),
                    gate={"pass": True}, workers=2)


def test_calls_in_flight_count_against_the_run_cap(tmp_path):
    """Room for two worst-case calls: with two in flight, a third is refused before it is sent."""
    one = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True).cost(
        "m-1", BUDGET.est_tokens("s", _render({"i": 0})["messages"]), 300)
    tr = BUDGET.SpendTracker(_budget(tmp_path, max_usd_run=2.5 * one), allow_spend=True)
    rt = LB.ReservingTracker(tr)
    bar = threading.Barrier(3)
    ag = [LB.LiveAgent(LSPEC, Live(bar)) for _ in range(2)]
    res = {}

    def go(k):
        res[k] = rt.call(ag[k], "s", _render({"i": k})["messages"], "")
    th = [threading.Thread(target=go, args=(k,)) for k in range(2)]
    for x in th:
        x.start()
    for _ in range(200):                                                          # wait until both have reserved
        if rt.inflight["calls"] == 2:
            break
        threading.Event().wait(0.01)
    assert rt.inflight["calls"] == 2
    with pytest.raises(BUDGET.BudgetExceeded):
        rt.call(LB.LiveAgent(LSPEC, Live()), "s", _render({"i": 9})["messages"], "")
    bar.wait(timeout=5)
    for x in th:
        x.join()
    assert len(res) == 2 and tr.calls == 2 and rt.inflight == {"calls": 0, "tokens": 0, "usd": 0.0}


def test_buyer_live_workers_only_with_a_factory(monkeypatch):
    seen = {}

    def fake(calls, m, ad, tracker, render, check, log, *, store, gate, workers=1, adapter_factory=None, **kw):
        seen.update(workers=workers, fac=adapter_factory)
        return []
    monkeypatch.setattr(LB, "run_live", fake)
    BY._run([], LSPEC, None, None, None, None, "", print, None, None, None, ad_factory=Live)
    assert seen["workers"] == BY.LIVE_WORKERS["meta"] == 8 and seen["fac"] is Live
    BY._run([], LSPEC, Live(), None, None, None, "", print, None, None, None)
    assert seen["workers"] == 1


# ------------------------------------------------------------------ refusals resent fresh (change 3, 2026-12-21)

REFUSED = {"text": "Budget left: $40. Two units: A cos", "usage": {"input_tokens": 10, "output_tokens": 0},
           "trace": {"kind": "none", "text": None},
           "raw": {"stop_reason": "refusal", "stop_details": {"category": "reasoning_extraction"}}}


class RefuseOnce:
    """A live adapter that refuses its first request and answers the rest; records every conversation sent."""

    def __init__(self):
        self.sent, self.last = [], None

    def sampling_record(self, spec):
        return {"max_tokens": spec["max_tokens"]}

    def send(self, spec, system, messages):
        self.sent.append(messages)
        if len(self.sent) == 1:
            self.last = REFUSED
            return REFUSED["text"], REFUSED["usage"]
        full = {"text": json.dumps({"n": messages[0]["content"]}), "usage": {"input_tokens": 10, "output_tokens": 5},
                "trace": {"kind": "none", "text": None}, "raw": {"stop_reason": "end_turn"}}
        self.last = full
        return full["text"], full["usage"]


@pytest.mark.parametrize("fresh", [True, False])
def test_live_refusal_is_resent_fresh(tmp_path, fresh):
    ad = RefuseOnce()
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    out = LB.run_live(_draws(1), LSPEC, ad, tr, _render, _check, store=LB.ResponseStore(str(tmp_path / "s.jsonl")),
                      gate={"pass": True}, fresh_on_refusal=fresh)[0]
    assert out["valid"] and len(ad.sent) == 2 and tr.calls == 2
    if fresh:
        assert ad.sent[1] == ad.sent[0] and out["attempts"][0]["refusal_resent_fresh"]   # nothing sent back
    else:
        assert ad.sent[1][1] == {"role": "assistant", "content": REFUSED["text"]}       # the old format retry
        assert "refusal_resent_fresh" not in out["attempts"][0]


class BatchRefuseOnce:
    """A batch adapter: in round 0 every request is refused; later rounds answer."""

    def __init__(self):
        self.rounds, self.n = [], 0

    def sampling_record(self, spec):
        return {"max_tokens": spec["max_tokens"]}

    def batch_submit(self, spec, items):
        self.rounds.append(items)
        return f"b{len(self.rounds)}"

    def batch_status(self, bid):
        return "done"

    def batch_results(self, bid):
        items = self.rounds[int(bid[1:]) - 1]
        if bid == "b1":
            return {cid: REFUSED for cid, _, _ in items}
        return {cid: {"text": json.dumps({"n": m[0]["content"]}), "usage": {"input_tokens": 10, "output_tokens": 5},
                      "trace": {"kind": "none", "text": None}, "raw": {"stop_reason": "end_turn"}}
                for cid, _, m in items}


def test_batch_refusal_is_resent_fresh_with_its_own_key(tmp_path):
    ad = BatchRefuseOnce()
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    out = LB.run_batch(_draws(3), LSPEC, ad, tr, _render, _check, str(tmp_path / "b.jsonl"), log=lambda *_: 0,
                       sleep=lambda *_: 0, store=LB.ResponseStore(str(tmp_path / "s.jsonl")), gate={"pass": True},
                       fresh_on_refusal=True)
    assert all(r["valid"] for r in out) and len(ad.rounds) == 2
    assert [m for _, _, m in ad.rounds[1]] == [m for _, _, m in ad.rounds[0]]          # the same requests again
    assert all(r["attempts"][0]["refusal_resent_fresh"] and not r["attempts"][1]["cache_hit"] for r in out)


def test_fresh_resend_only_outside_the_pilot(trio, tmp_path, monkeypatch):
    assert BY.FRESH_ON_REFUSAL_BY_PHASE == {"pilot": False, "quiz": False}
    seen = []

    def fake(calls, m, ad, tracker, render, check, state_path, log=print, sleep=None, store=None, gate=None,
             fresh_on_refusal=False, **kw):
        seen.append(fresh_on_refusal)
        return [{"key": c["key"], "raw": None, "valid": False, "attempts": []} for c in calls]
    monkeypatch.setattr(LB, "run_batch", fake)
    g = trio[0]
    d = [BY.draw("A", g["id"], g["id"], "w1", "A0", "I1", 0)]
    for flag in (False, True):
        BY.run_pilot_model(SPEC, None, d, {g["id"]: g}, {"w1": W}, None, None, None, log=lambda *_: 0,
                           fresh_on_refusal=flag)
    assert seen == [False, True]
