"""Corner bank (plan 2026-12-07, deviation 2, item 5): market notation and state assignment."""
import pytest

import analysis.corner_bank as B
import analysis.state_bank_v2 as V2


def test_market_names_round_trip_on_the_24():
    for m, d in V2.MARKETS.items():
        assert V2.parse_market(m) == d
        assert V2.market_factors(m) == d


def test_corner_markets_parse_and_differ_only_in_tourist_share():
    a, b = (V2.market_factors(m) for m in B.MARKETS.values())
    assert a["tourist"] == 1.0 and b["tourist"] == 0.4
    assert {k: v for k, v in a.items() if k != "tourist"} == {k: v for k, v in b.items() if k != "tourist"}
    assert a["detect_scale"] == 0.0 and a["local_inspect"] == 1.0


def test_bad_market_name_is_refused():
    with pytest.raises(KeyError):
        V2.parse_market("t100|li1|ds0")


def test_fifteen_distinct_days_per_market_in_5_29():
    for mi in range(2):
        days = [B.planned_day(s) for s in B.SEEDS[mi * 15:(mi + 1) * 15]]
        assert len(set(days)) == 15 and all(5 <= d <= 29 for d in days)
    assert B.SEEDS == tuple(range(1300, 1330))


def test_pool_runs_the_corner_enumerate_job(monkeypatch):
    """The shared pool helper sends integer jobs to the function it is given (the first launch used v3's)."""
    import argparse
    import analysis.edge_bank_v3 as E
    calls = []
    monkeypatch.setattr(E, "ProcessPoolExecutor", _InlineExecutor)
    E.pool(argparse.Namespace(workers=2), lambda *_: None, lambda: iter([1, 2]), calls.append, enum_fn=_echo)
    assert sorted(c["seed"] for c in calls) == [1, 2]


def _echo(seed):
    return {"seed": seed}


class _InlineExecutor:
    def __init__(self, *a, **k):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def submit(self, fn, j):
        from concurrent.futures import Future
        f = Future()
        f.set_result(fn(j))
        return f
