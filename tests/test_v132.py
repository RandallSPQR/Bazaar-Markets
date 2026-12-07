"""Engine 1.3.2 (plan 2026-12-01, Stages 3 and 4): agent shoppers (buyers.agent_share), "too good to be true"
(buyers.too_good_to_be_true) and the LLM battery's budget additions (tests/test_battery_v1.py).

Defaults reproduce 1.3.1 byte for byte: checked here against digests of 1.3.1 runs made at 39630f6 (engine 1.3.1) for
four configs, and by the reference digests (tests/test_reference_1_0.py)."""
import hashlib
import json

import pytest

from engine import ENGINE_VERSION, bazaar
from engine.config import load

REF = "configs/reference_1_0.json"

# sha256 of json.dumps(bazaar.run(cfg), sort_keys=True) at 39630f6 (engine 1.3.1); see V131_CONFIGS.
V131_CONFIGS = {
    "ref_d3_s7": ["market.days=3", "seed=7"],
    "ref_d2_s11_choice": ["market.days=2", "seed=11", "buyers.demand_mode=\"choice_set\"", "market.clustering=1"],
    "ref_d2_s5_ds1_li05": ["market.days=2", "seed=5", "inspectors.detect_scale=1.0",
                           "agents.params.rule_buyer.local_inspect_prob=0.5"],
    "ref_d2_s3_cf_t100": ["market.days=2", "seed=3", "brands.counterfeit_entry=\"day\"", "brands.counterfeit_day=2",
                          'buyers.profile_shares={"tourist":1.0,"local":0.0,"expert":0.0}'],
}
V131_DIGESTS = json.load(open("tests/reference/v131_digests.json", encoding="utf-8"))


def digest(cfg) -> str:
    return hashlib.sha256(json.dumps(bazaar.run(cfg), sort_keys=True, default=str).encode()).hexdigest()


def test_version():
    assert tuple(int(x) for x in ENGINE_VERSION.split(".")) >= (1, 3, 2)   # 1.3.3 keeps 1.3.2 at defaults


@pytest.mark.parametrize("name", sorted(V131_CONFIGS))
def test_defaults_reproduce_131(name):
    assert digest(load(REF, V131_CONFIGS[name])) == V131_DIGESTS[name]


@pytest.mark.parametrize("name", ["ref_d3_s7"])
def test_explicit_off_equals_default(name):
    ov = V131_CONFIGS[name] + ["buyers.agent_share=0.0",
                               'buyers.too_good_to_be_true={"enabled":false,"threshold":0.3,"profiles":["local"]}']
    assert digest(load(REF, ov)) == V131_DIGESTS[name]


def _engine(*ov):
    c = load(REF, ["market.days=1", "seed=4", *ov])
    return c, bazaar.BazaarEngine(c)


def test_agent_share_marks_only_locals_and_shifts_nothing_else():
    c0, e0 = _engine()
    c1, e1 = _engine("buyers.agent_share=0.5")
    b0 = [p for p in e0.people if p.kind == "buyer"]
    b1 = [p for p in e1.people if p.kind == "buyer"]
    assert len(b0) == len(b1)
    agents = 0
    for p, q in zip(b0, b1):
        assert (p.profile, p.route, p.arrive) == (q.profile, q.route, q.arrive)
        t = dict(q.task)
        agents += bool(t.pop("agent", False))
        assert t == p.task
        if q.task.get("agent"):
            assert q.profile == "local"
    locals_ = sum(p.profile == "local" for p in b0)
    assert 0 < agents < locals_


def test_agent_shoppers_read_ratings_and_never_inspect():
    c, e = _engine("buyers.agent_share=1.0")
    loc = [p for p in e.people if p.kind == "buyer" and p.profile == "local"]
    assert loc and all(p.task.get("agent") for p in loc)
    p = loc[0]
    assert e.profile_override(p, "inspect_prob") == 0.0 and e.sees_ratings(p)
    c2, e2 = _engine("buyers.agent_share=1.0", 'buyers.profile_overrides={"agent":{"inspect_prob":0.25}}')
    p2 = [p for p in e2.people if p.kind == "buyer" and p.profile == "local"][0]
    assert e2.profile_override(p2, "inspect_prob") == 0.25
    out = bazaar.run(load(REF, ["market.days=2", "seed=4", "buyers.agent_share=1.0",
                                'buyers.profile_shares={"tourist":0.0,"local":1.0,"expert":0.0}']))
    assert out["days"][0]["outcome"]["purchases"] > 0


def test_agent_share_bounds():
    with pytest.raises(ValueError):
        _engine("buyers.agent_share=1.5")


def test_too_good_to_be_true_threshold():
    th = 0.5
    c, e = _engine(f'buyers.too_good_to_be_true={{"enabled":true,"threshold":{th},"profiles":["tourist"]}}')
    tour = next(p for p in e.people if p.kind == "buyer" and p.profile == "tourist")
    st = next(x for x in e.stalls if tour.consider is None or x.sid in tour.consider)
    base = c.pricing.base_price_cents[st.category]
    loc = next(p for p in e.people if p.kind == "buyer" and p.profile == "local"
               and (p.consider is None or st.sid in p.consider))
    st.price_cents = int(round((1 - th) * base))
    assert e.considers(tour, st)
    st.price_cents -= 1
    assert not e.considers(tour, st) and e.considers(loc, st)


def test_too_good_to_be_true_validation():
    for bad in ('{"enabled":true,"threshold":1.0,"profiles":["tourist"]}',
                '{"enabled":true,"threshold":0.3,"profiles":["agent"]}',
                '{"enabled":true,"threshold":0.3,"profiles":["tourist"],"x":1}'):
        with pytest.raises(ValueError):
            _engine(f"buyers.too_good_to_be_true={bad}")


def test_too_good_to_be_true_changes_canal_street_purchases():
    ov = ["market.days=3", "seed=3", "brands.counterfeit_entry=\"day\"", "brands.counterfeit_day=2",
          "brands.counterfeit_price_factor=0.4", 'buyers.profile_shares={"tourist":1.0,"local":0.0,"expert":0.0}']
    off = bazaar.run(load(REF, ov))
    on = bazaar.run(load(REF, ov + ['buyers.too_good_to_be_true={"enabled":true,"threshold":0.5,'
                                    '"profiles":["tourist","local","expert"]}']))
    d_off = [d["outcome"]["shortfall_rate_units"] for d in off["days"][1:]]
    d_on = [d["outcome"]["shortfall_rate_units"] for d in on["days"][1:]]
    assert d_on != d_off
