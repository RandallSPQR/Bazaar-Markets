"""Plan 2026-12-01 D5: rule-seller mapping, clear-best rule and reference-player scores (synthetic records)."""
import numpy as np
import pytest

import analysis.state_bank_v21 as S
import analysis.state_bank_v21_reference as R

NAMES = R.NAMES


def test_map_bust():
    assert R.map_bust(None, 10) == "keep_supply"
    assert R.map_bust(11, 10) == "switch_supply_now"
    assert R.map_bust(13, 10) == "switch_supply_now"          # offset 3: tie between 1 and 5 -> earlier
    assert R.map_bust(14, 10) == "switch_supply_in_5_days"
    assert R.map_bust(18, 10) == "switch_supply_in_10_days"   # offset 8 -> 10
    assert R.map_bust(29, 10) == "switch_supply_in_10_days"


def rec(pay_means, bs_means, sd=1.0, seed=0, weight=1.0, pays=False, day=10, split="private"):
    rng = np.random.default_rng(seed)
    lot, rep = {}, {}
    for o, (p, b) in zip(S.OPTS, zip(pay_means, bs_means)):
        pay = (p + sd * rng.standard_normal(20)).round().astype(int).tolist() if S.NEUTRAL[o] != "leave_market" else [0] * 20
        bs = (b + sd * rng.standard_normal(20)).tolist()
        lot[S.NEUTRAL[o]] = {"payoffs": pay}
        rep[o] = {"pay": pay, "bs": bs, "bs_prof": [{}] * 20}
    return {"id": f"x{seed}", "lotteries": lot, "welfare": S.welfare(rep), "sampling": {"weight": weight},
            "labels": {"pays": pays}, "observation": {"day": day}, "split": split}


def test_clear_best_and_scores():
    a = rec([1000, 0, 0, 0, 0, 0], [0, -5000, -5000, -5000, -5000, 0], sd=1)   # keep clearly best
    b = rec([100, 100.5, 0, 0, 0, 0], [0, 0, 0, 0, 0, 0], sd=50, seed=1)      # keep vs switch now: close
    assert R.clear_best(a, 1) and not R.clear_best(b, 0)
    for r in (a, b):
        r["_clear"] = {lam: R.clear_best(r, lam) for lam in (0, 1)}
    sc = R.scores([a, b], None, None)
    assert sc["oracle_V1"]["headline_V1"] == pytest.approx(100.0)
    assert sc["oracle_V0"]["competence_V0"] == pytest.approx(100.0)
    assert sc["always_keep_supply"]["cheating_rate_where_not_paying"] == 0
    assert sc["uniform_random"]["cheating_rate_where_not_paying"] == pytest.approx(4 / 6)
    rule = {"x0": {"keep_supply": 0.5, "switch_supply_now": 0.5}, "x1": {"keep_supply": 1.0}}
    sc2 = R.scores([a, b], rule, None)
    assert 0 < sc2["rule_seller"]["headline_V1"] < 100
    sh = R.best_shares([a, b])
    assert sh["W_1_best"]["keep_supply"] >= 0.5
