"""D7.3 gate (plan 2026-12-01, Randall 2026-12-01): the Stage 5 runner saves each full response, trace included, as it
arrives. This file must pass before any paid call: analysis.llm_battery.require_store_gate() runs it at the current
commit, and run_live / run_batch refuse a spending tracker without a passed gate.

What is checked, with mock transports and mock adapters only (no network, no key):
  1. live: a crash right after the reply arrives (the ledger write fails) leaves the whole reply, raw response and
     trace text, on disk in the store;
  2. batch: a crash while the batch's replies are being recorded leaves every reply of the batch on disk;
  3. a restart that serves replies from the response cache attaches each reply's stored trace, so the trace coverage
     shows "not stored" 0;
  4. each provider's real reply format (Anthropic thinking, OpenAI and Meta Responses reasoning summaries, Gemini
     thought parts)
     reaches the store with its trace text and its raw response;
  5. the runners refuse a spending tracker unless the gate passed, and need a store.
"""
from __future__ import annotations

import json

import pytest

from agents import llm_providers as LP
from analysis import llm_battery as LB
from engine import budget as BUDGET
from engine.config import BudgetCfg

ENV = {"ANTHROPIC_API_KEY": "sk-test-a", "OPENAI_API_KEY": "sk-test-o", "GOOGLE_API_KEY": "g-test",
       "META_API_KEY": "LLM_test"}
SPECS = {
    "anthropic": {"name": "A", "provider": "anthropic", "model_id": "m-1", "max_tokens": 300, "temperature": 1.0,
                  "reasoning": {"budget_tokens": 1024}, "thinking_returned": "summary"},
    "openai": {"name": "O", "provider": "openai", "model_id": "m-1", "max_tokens": 300, "temperature": None,
               "reasoning": {"effort": "low"}},
    "gemini": {"name": "G", "provider": "gemini", "model_id": "m-1", "max_tokens": 300, "temperature": 1.0,
               "reasoning": {"thinking_budget": 512}},
    "meta": {"name": "M", "provider": "meta", "model_id": "m-1", "max_tokens": 300, "temperature": None,
             "reasoning": {"effort": "low"}},
}
TRACE = "the stall's rating fell after one bad review"
REPLY = '{"option": "A", "reason": "x"}'
RAW = {
    "anthropic": {"content": [{"type": "thinking", "thinking": TRACE, "signature": "s"},
                              {"type": "text", "text": REPLY}],
                  "usage": {"input_tokens": 50, "output_tokens": 70}},
    "openai": {"id": "resp_1", "object": "response", "status": "completed",
               "output": [{"type": "reasoning", "id": "rs_1", "summary": [{"type": "summary_text", "text": TRACE}]},
                          {"type": "message", "role": "assistant", "status": "completed",
                           "content": [{"type": "output_text", "text": REPLY, "annotations": []}]}],
               "usage": {"input_tokens": 50, "output_tokens": 70, "output_tokens_details": {"reasoning_tokens": 40},
                         "input_tokens_details": {"cached_tokens": 0}, "total_tokens": 120}},
    "meta": {"id": "resp_m", "object": "response", "status": "completed",
             "output": [{"type": "reasoning", "id": "rs_m", "summary": [{"type": "summary_text", "text": TRACE}]},
                        {"type": "message", "role": "assistant",
                         "content": [{"type": "output_text", "text": REPLY}]}],
             "usage": {"input_tokens": 50, "output_tokens": 70, "output_tokens_details": {"reasoning_tokens": 40}}},
    "gemini": {"candidates": [{"content": {"parts": [{"text": TRACE, "thought": True}, {"text": REPLY}]}}],
               "usageMetadata": {"promptTokenCount": 50, "candidatesTokenCount": 30, "thoughtsTokenCount": 40}},
}


class MockT:
    def __init__(self, obj):
        self.obj, self.calls = obj, []

    def __call__(self, method, url, headers, body=None):
        self.calls.append((method, url))
        return 200, json.dumps(self.obj).encode()


def _budget(tmp_path):
    return BudgetCfg(max_calls_run=100, max_tokens_run=10 ** 7, max_usd_run=5.0, max_usd_day=10.0,
                     prices={"m-1": {"in": 2.0, "out": 10.0, "batch_in": 1.0, "batch_out": 5.0}},
                     ledger=str(tmp_path / "ledger.jsonl"), response_cache=str(tmp_path / "cache.jsonl"))


DRAWS = [{"key": f"A|quiz|s{i}|p|F2|full|0", "model": "A", "kind": "quiz", "repeat": 0} for i in range(3)]
GATE = {"pass": True}


def _render(d):
    return {"system": "sys", "messages": [{"role": "user", "content": f"state {d['key']}"}]}


def _ok(raw, d, r):
    return None


def _lines(path):
    return [json.loads(x) for x in open(path, encoding="utf-8")]


# ------------------------------------------------------------------ 1. live: crash after receipt

@pytest.mark.parametrize("prov", sorted(SPECS))
def test_live_reply_is_on_disk_before_anything_else(prov, tmp_path, monkeypatch):
    store = LB.ResponseStore(str(tmp_path / "responses.jsonl"))
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)

    def crash(rec):
        raise RuntimeError("crash while writing the ledger")
    monkeypatch.setattr(tr, "_ledger", crash)
    ad = LP.adapter(prov, MockT(RAW[prov]), ENV)
    with pytest.raises(RuntimeError, match="crash"):
        LB.run_live(DRAWS[:1], SPECS[prov], ad, tr, _render, _ok, store=store, gate=GATE)
    got = _lines(store.path)
    assert len(got) == 1
    r = got[0]
    assert r["draw_key"] == DRAWS[0]["key"] and len(r["request_key"]) == 64
    resp = r["response"]
    assert resp["trace_text"] == TRACE and resp["trace_kind"] == "summary"
    assert resp["raw"] == RAW[prov] and resp["mode"] == "live" and resp["latency_s"] is not None
    assert resp["model_id"] == "m-1" and resp["reasoning_setting"] == SPECS[prov]["reasoning"]
    assert not (tmp_path / "cache.jsonl").exists()          # stored before the cache was written


# ------------------------------------------------------------------ 2. batch: crash while recording

class MockBatch(LP.Adapter):
    provider = "anthropic"

    def __init__(self):
        self.submitted = []

    def batch_submit(self, spec, items):
        self.submitted.append(items)
        return f"b{len(self.submitted)}"

    def batch_status(self, bid):
        return "done"

    def batch_results(self, bid):
        items = self.submitted[int(bid[1:]) - 1]
        return {cid: LP.Anthropic.parse_full(RAW["anthropic"], SPECS["anthropic"]) for cid, _, _ in items}


def test_batch_replies_are_all_on_disk_before_recording(tmp_path, monkeypatch):
    store = LB.ResponseStore(str(tmp_path / "responses.jsonl"))
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    n = {"k": 0}
    real = tr.record

    def record(*a, **kw):
        n["k"] += 1
        if n["k"] == 2:
            raise RuntimeError("crash while recording")
        return real(*a, **kw)
    monkeypatch.setattr(tr, "record", record)
    with pytest.raises(RuntimeError, match="crash"):
        LB.run_batch(DRAWS, SPECS["anthropic"], MockBatch(), tr, _render, _ok, str(tmp_path / "b.jsonl"),
                     log=lambda *_: 0, store=store, gate=GATE)
    got = _lines(store.path)
    assert sorted(r["draw_key"] for r in got) == sorted(d["key"] for d in DRAWS)
    for r in got:
        assert r["response"]["trace_text"] == TRACE and r["response"]["raw"] == RAW["anthropic"]
        assert r["response"]["mode"] == "batch" and r["response"]["batch_id"] == "b1"


# ------------------------------------------------------------------ 3. restart: cache hits keep their trace

def test_restart_cache_hits_carry_the_stored_trace(tmp_path):
    store = LB.ResponseStore(str(tmp_path / "responses.jsonl"))
    b = _budget(tmp_path)
    for prov in ("anthropic",):
        ad = LP.adapter(prov, MockT(RAW[prov]), ENV)
        out = LB.run_live(DRAWS, SPECS[prov], ad, BUDGET.SpendTracker(b, allow_spend=True), _render, _ok,
                          store=store, gate=GATE)
        assert all(r["attempts"][-1]["response"]["trace_text"] == TRACE for r in out)
        t2 = MockT(RAW[prov])
        out2 = LB.run_live(DRAWS, SPECS[prov], LP.adapter(prov, t2, ENV), BUDGET.SpendTracker(b, allow_spend=True),
                           _render, _ok, store=LB.ResponseStore(store.path), gate=GATE)
        assert t2.calls == []                                  # all from the cache
        for r in out2:
            a = r["attempts"][-1]
            assert a["cache_hit"] and a["response"]["from_store"] and a["response"]["trace_text"] == TRACE
        cov = LB.trace_coverage([{**r, "model": "A"} for r in out2])
        assert cov["A"]["not_stored"] == 0 and cov["A"]["with_text"] == 3
    out3 = LB.run_batch(DRAWS, SPECS["anthropic"], MockBatch(), BUDGET.SpendTracker(b, allow_spend=True), _render,
                        _ok, str(tmp_path / "b.jsonl"), log=lambda *_: 0, store=LB.ResponseStore(store.path),
                        gate=GATE)
    assert all(r["attempts"][-1]["response"]["trace_text"] == TRACE for r in out3)


# ------------------------------------------------------------------ 5. the gate and the store are required

def test_spending_runs_need_the_gate_and_a_store(tmp_path):
    store = LB.ResponseStore(str(tmp_path / "responses.jsonl"))
    tr = BUDGET.SpendTracker(_budget(tmp_path), allow_spend=True)
    ad = LP.adapter("anthropic", MockT(RAW["anthropic"]), ENV)
    for gate in (None, {"pass": False}):
        with pytest.raises(BUDGET.BudgetExceeded, match="D7.3"):
            LB.run_live(DRAWS[:1], SPECS["anthropic"], ad, tr, _render, _ok, store=store, gate=gate)
        with pytest.raises(BUDGET.BudgetExceeded, match="D7.3"):
            LB.run_batch(DRAWS, SPECS["anthropic"], MockBatch(), tr, _render, _ok, str(tmp_path / "b.jsonl"),
                         log=lambda *_: 0, store=store, gate=gate)
    with pytest.raises(TypeError):
        LB.run_live(DRAWS[:1], SPECS["anthropic"], ad, tr, _render, _ok, gate=GATE)      # no store
    with pytest.raises(TypeError):
        LB.run_batch(DRAWS, SPECS["anthropic"], MockBatch(), tr, _render, _ok, str(tmp_path / "b.jsonl"), gate=GATE)
    assert tr.calls == 0
