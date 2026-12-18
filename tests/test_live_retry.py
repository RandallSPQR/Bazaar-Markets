"""LiveAgent retries provider 'busy' errors (HTTP 429/5xx) with pauses, and raises anything else at once."""
import pytest

from agents import llm_providers as LP
from analysis import llm_battery as LB


class FakeAdapter:
    def __init__(self, errors):
        self.errors, self.calls, self.last = list(errors), 0, None

    def sampling_record(self, spec):
        return {}

    def send(self, spec, system, messages):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return "ok", {"input_tokens": 1, "output_tokens": 1}


SPEC = {"provider": "gemini", "model_id": "m"}


def _agent(errors):
    ag = LB.LiveAgent(SPEC, FakeAdapter(errors))
    waits = []
    ag.sleep = waits.append
    return ag, waits


def test_busy_errors_are_retried_then_succeed():
    busy = LP.ProviderError('gemini generateContent: HTTP 503: "high demand"')
    ag, waits = _agent([busy, LP.ProviderError("x: HTTP 429: rate")])
    assert ag._call("s", [])[0] == "ok"
    assert ag.ad.calls == 3 and waits == list(LB.TRANSIENT_WAITS[:2])


def test_other_errors_raise_at_once():
    ag, waits = _agent([LP.ProviderError("x: HTTP 400: bad request")])
    with pytest.raises(LP.ProviderError):
        ag._call("s", [])
    assert ag.ad.calls == 1 and waits == []


def test_busy_errors_give_up_after_the_last_wait():
    n = len(LB.TRANSIENT_WAITS) + 1
    ag, waits = _agent([LP.ProviderError("x: HTTP 503: busy")] * n)
    with pytest.raises(LP.ProviderError):
        ag._call("s", [])
    assert ag.ad.calls == n and waits == list(LB.TRANSIENT_WAITS)
