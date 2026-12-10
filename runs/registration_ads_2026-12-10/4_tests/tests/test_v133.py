"""Engine 1.3.3 (plan 2026-12-07, part 1): stalls.cheap_supply_q, the cheap-supply quality range (bust-outs and cheap
licensees only).

Defaults reproduce 1.3.2 byte for byte: checked against digests of 1.3.2 runs made at 9ec2b04 (engine 1.3.2) for the
four configs of tests/test_v132.py plus a scheduled bust-out and a cheap licence (tests/reference/v132_digests.json)."""
import hashlib
import json

import pytest

from engine import ENGINE_VERSION, bazaar
from engine.config import load

REF = "configs/reference_1_0.json"
D = json.load(open("tests/reference/v132_digests.json", encoding="utf-8"))
CONFIGS = D["_meta"]["configs"]
BUST = CONFIGS["ref_d3_s7_bust"]
LIC = CONFIGS["ref_d3_s7_cheaplic"]


def digest(cfg) -> str:
    return hashlib.sha256(json.dumps(bazaar.run(cfg), sort_keys=True, default=str).encode()).hexdigest()


def test_version():
    assert tuple(int(x) for x in ENGINE_VERSION.split(".")) >= (1, 3, 3)   # 1.4.0 keeps 1.3.3 at defaults


def test_digests_made_on_132():
    assert D["_meta"]["engine_version"] == "1.3.2" and len(CONFIGS) == 6


@pytest.mark.parametrize("name", sorted(CONFIGS))
def test_defaults_reproduce_132(name):
    assert digest(load(REF, CONFIGS[name])) == D[name]


@pytest.mark.parametrize("name", ["ref_d3_s7_bust", "ref_d3_s7_cheaplic"])
def test_explicit_null_and_q_low_equal_default(name):
    assert digest(load(REF, CONFIGS[name] + ["stalls.cheap_supply_q=null"])) == D[name]
    assert digest(load(REF, CONFIGS[name] + ["stalls.cheap_supply_q=[0.15,0.45]"])) == D[name]


def _qualities(ov):
    """Day-1 true quality of every seconds and deceptive stall, and the run result."""
    cfg = load(REF, ov)
    e = bazaar.BazaarEngine(cfg)
    q0 = {st.sid: st.q_true for st in e.stalls if st.stype in ("seconds", "deceptive")}
    return q0, bazaar.run(cfg)


def test_bust_quality_in_range_and_others_unchanged():
    q_def, r_def = _qualities(BUST)
    q_new, r_new = _qualities(BUST + ["stalls.cheap_supply_q=[0.62,0.68]"])
    assert q_def == q_new
    qs = [b["q_true"] for d in r_new["days"] for b in d["bust_outs"]]
    assert qs and all(0.62 <= q <= 0.68 for q in qs)


def test_cheap_licensee_quality_in_range_and_others_unchanged():
    q_def, _ = _qualities(LIC)
    q_new, r = _qualities(LIC + ["stalls.cheap_supply_q=[0.62,0.68]"])
    assert q_def == q_new
    lq = r["days"][-1]["outcome"]["licensing"]["owners"]["s01"]["licensee_q"]
    assert lq and all(0.62 <= q <= 0.68 for q in lq.values())


def test_same_draw_mapped_to_new_range():
    from engine import brands as B
    from types import SimpleNamespace
    c0 = load(REF, ["seed=7"])
    c1 = load(REF, ["seed=7", "stalls.cheap_supply_q=[0.62,0.68]"])
    for idx in range(10):
        st = SimpleNamespace(idx=idx)
        u0 = (B.bust_quality(c0, st) - 0.15) / 0.30
        u1 = (B.bust_quality(c1, st) - 0.62) / 0.06
        assert abs(u0 - u1) < 2e-3


@pytest.mark.parametrize("bad", ["[0.7,0.6]", "[-0.1,0.5]", "[0.5,1.2]", "[0.5]", '"x"', "[true,0.5]"])
def test_validation(bad):
    with pytest.raises(ValueError):
        bazaar.run(load(REF, ["market.days=2", "seed=7", f"stalls.cheap_supply_q={bad}"]))
