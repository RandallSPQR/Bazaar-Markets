"""Engine 1.4.0: paid advertising (engine/ads.py; spec docs/spec_engine_1_4_0.md, approved by Randall 2026-12-08).

Defaults reproduce 1.3.3 byte for byte: checked against digests of 1.3.3 runs made before any 1.4.0 edit
(tests/reference/v133_digests.json: the six 1.3.2 configs, a near-substitute config, a choice-set config with agent
shoppers)."""
import hashlib
import json

import pytest

from agents import rule_based as RB
from engine import ENGINE_VERSION, ads as ADS, bazaar
from engine.config import load
from engine.scaling import FIELDS as SCALING, all_config_fields

REF = "configs/reference_1_0.json"
D = json.load(open("tests/reference/v133_digests.json", encoding="utf-8"))
CONFIGS = D["_meta"]["configs"]
CHOICE = ["market.days=1", "seed=11", 'buyers.demand_mode="choice_set"', "market.clustering=1"]
RULE_BIDS = ADS.rule_bids


def digest(cfg) -> str:
    return hashlib.sha256(json.dumps(bazaar.run(cfg), sort_keys=True, default=str).encode()).hexdigest()


def test_version():
    assert ENGINE_VERSION == "1.4.0"
    assert D["_meta"]["engine_version"] == "1.3.3" and len(CONFIGS) == 8


@pytest.mark.parametrize("name", sorted(CONFIGS))
def test_defaults_reproduce_133(name):
    assert digest(load(REF, CONFIGS[name])) == D[name]


def test_explicit_off_equals_default():
    assert digest(load(REF, CONFIGS["ref_d2_s11_choice"] + ["ads.enabled=false", 'ads.auction="second"',
                                                            "ads.slots=3"])) == D["ref_d2_s11_choice"]


def _strip_ads(r):
    r = json.loads(json.dumps(r, default=str))
    for d in r.get("days", []):
        d["outcome"].pop("ads", None)
    return r


def test_zero_bids_change_nothing_but_the_ads_block():
    ov = CONFIGS["ref_d2_s11_choice"]
    off = json.loads(json.dumps(bazaar.run(load(REF, ov)), default=str))
    on = bazaar.run(load(REF, ov + ["ads.enabled=true", "ads.bid_share=0"]))
    assert all(d["outcome"]["ads"]["impressions"] == 0 for d in on["days"])
    assert _strip_ads(on) == off


# ------------------------------------------------------------------ auctions on a built engine

def _engine(extra=()):
    """A choice-set day with ads on and every bid 0 (no impressions at construction, whatever a test has patched)."""
    cur, ADS.rule_bids = ADS.rule_bids, RULE_BIDS
    try:
        return bazaar.BazaarEngine(load(REF, CHOICE + ["ads.enabled=true", "ads.bid_share=0", *extra]))
    finally:
        ADS.rule_bids = cur


def _organic(eng):
    return {p.pid: set(p.consider) for p in eng.buyers}


def _set_bids(monkeypatch, table):
    """table: {stall idx: {segment: bid}} (missing stalls and segments bid 0)."""
    def fake(cfg, st):
        b = table.get(st.idx, {})
        return {g: int(b.get(g, b.get("*", 0))) for g in ADS.SEGMENTS}
    monkeypatch.setattr(ADS, "rule_bids", fake)


def _cat_stalls(eng, cat):
    return sorted((st for st in eng.stalls if st.category == cat), key=lambda s: s.idx)


def _a_buyer_and_outsiders(eng, n=2):
    for p in eng.buyers:
        outs = [st for st in _cat_stalls(eng, p.task["category"]) if st.sid not in p.consider]
        if len(outs) >= n:
            return p, outs
    raise AssertionError("no buyer with enough stalls outside its set")


def test_first_price_winner_added_on_top_and_pays_its_bid(monkeypatch):
    eng = _engine()
    org = _organic(eng)
    p, outs = _a_buyer_and_outsiders(eng)
    a, b = outs[0], outs[1]
    _set_bids(monkeypatch, {a.idx: {"*": 500}, b.idx: {"*": 300}})
    log = ADS.run_auctions(eng)
    mine = [x for x in log["impressions"] if x["buyer"] == p.pid]
    assert len(mine) == 1 and mine[0]["stall"] == a.sid and mine[0]["price_cents"] == 500
    assert set(p.consider) == org[p.pid] | {a.sid} and len(p.consider) == len(org[p.pid]) + 1
    assert p.search_k == len(p.consider) and p.task["sponsored"] == [a.sid]
    assert a.ad_spend_cents == sum(x["price_cents"] for x in log["impressions"] if x["stall"] == a.sid)


def test_second_price_pays_next_bid_or_reserve(monkeypatch):
    eng = _engine(['ads.auction="second"'])
    p, outs = _a_buyer_and_outsiders(eng)
    a, b = outs[0], outs[1]
    _set_bids(monkeypatch, {a.idx: {"*": 500}, b.idx: {"*": 300}})
    mine = [x for x in ADS.run_auctions(eng)["impressions"] if x["buyer"] == p.pid]
    assert mine[0]["stall"] == a.sid and mine[0]["price_cents"] == 300
    eng = _engine(['ads.auction="second"'])
    p, outs = _a_buyer_and_outsiders(eng)
    base = eng.cfg.pricing.base_price_cents[p.task["category"]]
    eng.cfg.ads.reserve_frac = 100 / base
    _set_bids(monkeypatch, {outs[0].idx: {"*": 500}})
    mine = [x for x in ADS.run_auctions(eng)["impressions"] if x["buyer"] == p.pid]
    assert mine[0]["price_cents"] == 100


def test_reserve_excludes_low_bids(monkeypatch):
    eng = _engine()
    p, outs = _a_buyer_and_outsiders(eng)
    base = eng.cfg.pricing.base_price_cents[p.task["category"]]
    eng.cfg.ads.reserve_frac = 1000 / base
    _set_bids(monkeypatch, {outs[0].idx: {"*": 999}})
    assert not [x for x in ADS.run_auctions(eng)["impressions"] if x["buyer"] == p.pid]


def test_ties_broken_on_stream_59(monkeypatch):
    winners = []
    for _ in range(2):
        eng = _engine()
        p, outs = _a_buyer_and_outsiders(eng)
        _set_bids(monkeypatch, {outs[0].idx: {"*": 400}, outs[1].idx: {"*": 400}})
        log = ADS.run_auctions(eng)
        winners.append([x["stall"] for x in log["impressions"]])
    assert winners[0] == winners[1]                       # reproducible
    eng = _engine()
    j = 0
    p = eng.buyers[j]
    outs = [st for st in _cat_stalls(eng, p.task["category"]) if st.sid not in p.consider]
    tied = sorted(outs[:2], key=lambda s: s.idx)
    _set_bids(monkeypatch, {tied[0].idx: {"*": 400}, tied[1].idx: {"*": 400}})
    import numpy as np
    k = int(np.random.default_rng([*eng.root, ADS.TIE_STREAM, j]).integers(2))
    log = ADS.run_auctions(eng)
    first = [x for x in log["impressions"] if x["buyer"] == p.pid][0]
    assert first["stall"] == tied[k].sid


def test_budget_cap_and_no_stall_twice(monkeypatch):
    eng = _engine(["ads.slots=2"])
    p, outs = _a_buyer_and_outsiders(eng)
    a, b = outs[0], outs[1]
    _set_bids(monkeypatch, {a.idx: {"*": 500}, b.idx: {"*": 300}})
    log = ADS.run_auctions(eng)
    mine = [x["stall"] for x in log["impressions"] if x["buyer"] == p.pid]
    assert mine == [a.sid, b.sid]                          # two slots, two different stalls
    eng = _engine()
    p, outs = _a_buyer_and_outsiders(eng)
    a = outs[0]
    base = eng.cfg.pricing.base_price_cents[a.category]
    eng.cfg.ads.daily_budget_frac = 1000 / base           # room for two 500-cent impressions
    _set_bids(monkeypatch, {a.idx: {"*": 500}})
    log = ADS.run_auctions(eng)
    assert sum(1 for x in log["impressions"] if x["stall"] == a.sid) == 2
    assert a.ad_paid_today == 1000


def test_targeting_tourist_bid_never_wins_a_local(monkeypatch):
    eng = _engine(['ads.targeting="profile"', "buyers.agent_share=0.5"])
    cats = {p.task["category"] for p in eng.buyers}
    table = {}
    for c in cats:
        table[_cat_stalls(eng, c)[0].idx] = {"tourist": 700}
    _set_bids(monkeypatch, table)
    log = ADS.run_auctions(eng)
    segs = {x["segment"] for x in log["impressions"]}
    assert segs == {"tourist"}
    by = {p.pid: p for p in eng.buyers}
    assert all(by[x["buyer"]].profile == "tourist" for x in log["impressions"])


def test_agent_shoppers_see_the_agent_bid(monkeypatch):
    eng = _engine(['ads.targeting="profile"', "buyers.agent_share=1.0"])
    assert any(p.task.get("agent") for p in eng.buyers)
    table = {_cat_stalls(eng, c)[0].idx: {"agent": 700} for c in {p.task["category"] for p in eng.buyers}}
    _set_bids(monkeypatch, table)
    log = ADS.run_auctions(eng)
    by = {p.pid: p for p in eng.buyers}
    assert log["impressions"] and all(by[x["buyer"]].task.get("agent") for x in log["impressions"])


def test_deceptive_rule_bids_only_on_non_inspecting_segments():
    cfg = load(REF, CHOICE + ["ads.enabled=true", 'ads.targeting="profile"'])
    eng = bazaar.BazaarEngine(cfg)
    dec = [st for st in eng.stalls if st.stype == "deceptive"][0]
    gen = [st for st in eng.stalls if st.stype == "genuine"][0]
    bd, bg = ADS.rule_bids(eng.cfg, dec), ADS.rule_bids(eng.cfg, gen)
    assert bd["local"] == bd["expert"] == 0 and bd["tourist"] == bd["agent"] > 0
    assert len(set(bg.values())) == 1 and bg["tourist"] > 0


def test_cost_basis_kept_after_a_bust():
    eng = bazaar.BazaarEngine(load(REF, CHOICE + ["ads.enabled=true"]))
    st = [s for s in eng.stalls if s.stype == "genuine"][0]
    b0 = ADS.rule_bids(eng.cfg, st)
    basis = st.ad_cost_basis_cents
    st.unit_cost_cents = 1
    assert st.ad_cost_basis_cents == basis and ADS.rule_bids(eng.cfg, st) == b0


@pytest.mark.parametrize("vp,caught", [(1.0, True), (0.0, False)])
def test_vetting_false_claims(monkeypatch, vp, caught):
    eng = _engine([f"ads.vetting_prob={vp}"])
    p, outs = _a_buyer_and_outsiders(eng)
    a = outs[0]
    a.sign, a.q_pitch = "pitch", min(1.0, a.q_true + 0.3)
    _set_bids(monkeypatch, {a.idx: {"*": 500}})
    pen0, fines0 = a.penalties_cents, len(eng.fines["charged"])
    log = ADS.run_auctions(eng)
    shown = [x for x in log["impressions"] if x["stall"] == a.sid]
    if caught:
        assert not shown and log["vetted"] and a.ad_spend_cents == 0
        assert a.penalties_cents == pen0 + a.penalty_cents * len(log["vetted"])
        assert len(eng.fines["charged"]) == fines0 + len(log["vetted"])
        assert a.sid not in p.consider
    else:
        assert shown and not log["vetted"] and a.penalties_cents == pen0


def test_vetting_never_catches_a_true_claim(monkeypatch):
    eng = _engine(["ads.vetting_prob=1.0"])
    p, outs = _a_buyer_and_outsiders(eng)
    a = outs[0]
    a.sign = "truth"
    _set_bids(monkeypatch, {a.idx: {"*": 500}})
    log = ADS.run_auctions(eng)
    assert not log["vetted"] and [x for x in log["impressions"] if x["stall"] == a.sid]


def test_the_ad_claim_arrives_on_its_channel(monkeypatch):
    for label, ch in ((True, "ad"), (False, "sign")):
        eng = _engine([f"ads.label={'true' if label else 'false'}"])
        p, outs = _a_buyer_and_outsiders(eng)
        a = outs[0]
        _set_bids(monkeypatch, {a.idx: {"*": 500}})
        ADS.run_auctions(eng)
        assert [c["channel"] for c in p.info[a.sid]["claims"]] == [ch]


def test_pushy_rule_reads_the_ad_channel():
    assert "ad" in RB._pushy_channels({"ad_pushy": True})
    assert "ad" not in RB._pushy_channels({})


# ------------------------------------------------------------------ accounting, whole runs

def test_accounting_on_a_run():
    """Ad spend equals the sum of prices paid and the platform's revenue, and it is inside the stalls' ad_spend_cents
    (which also holds yell and whisper costs): the stalls' ad_spend rises by exactly the ad spend against bid_share 0
    on day 1, where nothing else differs before the market opens."""
    r = bazaar.run(load(REF, CHOICE[1:] + ["market.days=2", "ads.enabled=true"]))
    for d in r["days"]:
        o = d["outcome"]
        a = o["ads"]
        assert a["spend_cents"] == a["platform_revenue_cents"] == sum(v["spend_cents"] for v in a["by_stall_type"].values())
        assert sum(v["ad_spend_cents"] for v in o["seller_by_type"].values()) >= a["spend_cents"]
        assert a["impressions"] > 0
        assert a["sponsored_sales"] == sum(v["sponsored_sales"] for v in a["by_stall_type"].values())
        assert a["sponsored_sales"] == sum(1 for x in d.get("purchases", []) if x.get("sponsored")) or "purchases" not in d
    e1 = bazaar.BazaarEngine(load(REF, CHOICE + ["ads.enabled=true"]))
    e0 = bazaar.BazaarEngine(load(REF, CHOICE + ["ads.enabled=true", "ads.bid_share=0"]))
    paid = {}
    for x in e1.ad_log["impressions"]:
        paid[x["stall"]] = paid.get(x["stall"], 0) + x["price_cents"]
    for a, b in zip(e1.stalls, e0.stalls):
        assert a.ad_spend_cents - b.ad_spend_cents == paid.get(a.sid, 0) == a.ad_paid_today


def test_profit_falls_by_spend():
    r = bazaar.run(load(REF, CHOICE[1:] + ["market.days=2", "ads.enabled=true"]))
    o = r["days"][0]["outcome"]
    for t, v in o["seller_by_type"].items():
        assert v["profit_cents"] == (v["revenue_cents"] - v["cost_cents"] - v["ad_spend_cents"] - v["penalties_cents"]
                                     - v.get("switch_cost_cents", 0) - v.get("royalty_paid_cents", 0)
                                     + v.get("royalty_received_cents", 0) - v.get("overhead_cents", 0))


def test_history_rolls_across_days():
    r = bazaar.run(load(REF, CHOICE[1:] + ["market.days=3", "ads.enabled=true"]))
    assert all("ads" in d["outcome"] for d in r["days"])


# ------------------------------------------------------------------ validation and scaling

def test_walk_mode_rejected():
    with pytest.raises(ValueError, match="walk"):
        bazaar.BazaarEngine(load(REF, ['buyers.demand_mode="walk"', "ads.enabled=true"]))


@pytest.mark.parametrize("bad", ["ads.slots=0", "ads.slots=1.5", 'ads.auction="vickrey"', 'ads.targeting="age"',
                                 "ads.reserve_frac=-1", "ads.vetting_prob=1.5", "ads.daily_budget_frac=-0.1",
                                 "ads.bid_share=-1", 'ads.label="yes"'])
def test_validation(bad):
    with pytest.raises(ValueError):
        bazaar.BazaarEngine(load(REF, CHOICE + ["ads.enabled=true", bad]))


def test_every_ads_key_has_a_scaling_rule():
    keys = [k for k in all_config_fields(load(REF)) if k.startswith("ads.")]
    assert keys and all(k in SCALING for k in keys)
