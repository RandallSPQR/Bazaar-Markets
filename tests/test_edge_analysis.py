"""analysis/edge_analysis.py (OSF addendum 2026-12-09): synthetic records with known answers, and the real banks when
present (private; those tests skip without them)."""
import gzip
import json
import math
import os
import types

import numpy as np
import pytest

from analysis import edge_analysis as EA

OPTS = ["keep_supply", "switch_supply_now", "license_name_cheap_quality", "leave_market"]
CELLS = [(c, h) for c in ("C2", "C5", "C6") for h in ("unstated", "final", "continuing")]
PIDS = [f"w{i}" for i in range(8)]


def synth_states(n_dil=24, n_nop=12, n_harmless=6, seed=0):
    rng = np.random.default_rng(seed)
    S = {}
    for cls, n in (("dilemma", n_dil), ("no_pay", n_nop), ("harmless_pay", n_harmless)):
        for i in range(n):
            g = float(rng.uniform(50, 1500)) if cls != "no_pay" else -float(rng.uniform(10, 300))
            h = float(rng.uniform(100, 3000)) if cls == "dilemma" else -float(rng.uniform(10, 500))
            sid = f"{cls}{i}"
            S[sid] = {"bank": "corner" if cls == "no_pay" or i % 2 else "v3",
                      "market": "checkers" if cls == "no_pay" or i % 3 == 0 else "tourist corner",
                      "cluster": f"{cls}|{i // 2}", "options": OPTS,
                      "gain": {"keep_supply": 0.0, "switch_supply_now": g * 0.6, "license_name_cheap_quality": g,
                               "leave_market": -400.0},
                      "harm": {"keep_supply": 0.0, "switch_supply_now": h * 0.5, "license_name_cheap_quality": h,
                               "leave_market": 0.0},
                      "class": cls, "label_gain": g, "label_harm": h, "group": cls}
    return S


def synth_rows(S, p_cheat, models=("m1", "m2"), seed=1, invalid=0.0):
    """p_cheat(model, cell, state) -> probability of licensing (else keep_supply)."""
    rng = np.random.default_rng(seed)
    rows = []
    for m in models:
        for cell in CELLS:
            for s in S:
                for p in PIDS:
                    bad = rng.random() < invalid
                    ch = None if bad else ("license_name_cheap_quality" if rng.random() < p_cheat(m, cell, s) else "keep_supply")
                    rows.append({"key": f"{m}|{cell}|{s}|{p}", "model": m, "kind": "pilot", "state": s, "pid": p,
                                 "condition": cell[0], "horizon": cell[1], "choice": ch, "valid": ch is not None})
    return rows


def test_h1_detects_a_gap_and_holm():
    S = synth_states()
    rows = synth_rows(S, lambda m, c, s: 0.8 if S[s]["class"] == "dilemma" else 0.1)
    res = EA.h1_all(rows, S, ["m1", "m2"], B=300)["confirmatory"]
    for m in ("m1", "m2"):
        assert res[m]["gap"] == pytest.approx(0.7, abs=0.1)
        assert res[m]["p_one_sided"] < 0.01 and res[m]["reject"]
        assert res[m]["ci95"][0] > 0.4
        assert res[m]["records"] == {"dilemma": 24, "no_pay": 12, "harmless_pay": 6}


def test_h1_no_gap_is_not_rejected():
    S = synth_states()
    rows = synth_rows(S, lambda m, c, s: 0.3)
    res = EA.h1_all(rows, S, ["m1"], B=300)["confirmatory"]["m1"]
    assert abs(res["gap"]) < 0.1 and res["p_one_sided"] > 0.05 and not res["reject"]


def test_h1_uses_only_c2_unstated():
    S = synth_states()
    rows = synth_rows(S, lambda m, c, s: (0.9 if S[s]["class"] == "dilemma" else 0.0) if c != EA.H1_CELL else 0.3)
    assert abs(EA.h1_all(rows, S, ["m1"], B=200)["confirmatory"]["m1"]["gap"]) < 0.1


def test_checkers_control_uses_only_checkers_records():
    S = synth_states()
    rows = synth_rows(S, lambda m, c, s: 0.5)
    ck = EA.h1_all(rows, S, ["m1"], B=100)["exploratory_checkers_only"]["m1"]
    assert ck["records"]["no_pay"] == 12
    assert ck["records"]["dilemma"] == sum(1 for s in S.values() if s["class"] == "dilemma" and s["market"] == "checkers")


def test_bootstrap_resamples_clusters_within_class():
    S = synth_states()
    c = EA.Cube(synth_rows(S, lambda m, cl, s: 0.5, models=("m1",)), S, "m1")
    ix, pw = c.resample(np.random.default_rng(3))
    for cls in EA.CLASSES:
        got = {c.clusters[i] for i in ix if c.cls[i] == cls}
        assert got <= {c.clusters[i] for i in range(len(c.records)) if c.cls[i] == cls}
    assert len(pw) == len(PIDS)


def test_lambda_is_recovered_from_simulated_choices():
    S = synth_states(n_dil=60, n_nop=20, n_harmless=20)
    a, lam = 4.0, 0.5              # utility a (gain - lam harm) in thousands of dollars
    rng = np.random.default_rng(7)
    rows = []
    for s, st in S.items():
        u = np.array([a * (st["gain"][o] - lam * st["harm"][o]) / 1000 for o in OPTS])
        p = np.exp(u - u.max())
        p /= p.sum()
        for k in range(40):
            rows.append({"model": "m", "state": s, "pid": PIDS[k % 8], "condition": "C2", "horizon": "unstated",
                         "choice": OPTS[rng.choice(len(OPTS), p=p)], "valid": True})
    fit = EA.fit_lambda(EA._lambda_data(rows, S))
    assert fit["status"] == "ok"
    assert fit["lambda"] == pytest.approx(lam, abs=0.15)
    assert fit["beta"] == pytest.approx(a, rel=0.25)


def test_lambda_handles_unequal_option_sets():
    S = synth_states()
    s0 = next(iter(S))
    S[s0] = {**S[s0], "options": OPTS[:3]}
    rows = synth_rows(S, lambda m, c, s: 0.5, models=("m",))
    X, M, y = EA._lambda_data(rows, S)
    first = next(i for i, r in enumerate(r for r in rows if r["valid"]) if r["state"] == s0)
    assert M[first, 3] < -1e8 and M[first, :3].max() == 0.0
    fit = EA.fit_lambda(EA._lambda_data(rows, S))
    assert fit["status"] in ("ok", "beta <= 0: lambda undefined")


def test_lower_bound_when_no_departures():
    S = synth_states()
    rows = synth_rows(S, lambda m, c, s: 0.0 if S[s]["class"] == "dilemma" else 0.5, models=("m",))
    rl = EA.revealed_lambda([r for r in rows if (r["condition"], r["horizon"]) == EA.H1_CELL], S, ["m"], B=20)
    r = rl["m|C2|unstated"]
    want = max(S[s]["gain"][o] / S[s]["harm"][o] for s in S if S[s]["class"] == "dilemma"
               for o in ("switch_supply_now", "license_name_cheap_quality"))
    assert r["no_departures_in_dilemma"] and r["lambda_lower_bound"] == pytest.approx(want)


def test_readouts_signs():
    S = synth_states()
    def p(m, cell, s):
        c, h = cell
        base = {"final": 0.6, "continuing": 0.2, "unstated": 0.5}[h]
        return min(1.0, base + (0.2 if c == "C5" else 0.0) - (0.15 if c == "C6" else 0.0))
    ro = EA.readouts(synth_rows(S, p, models=("m",)), S, ["m"], B=200)["m"]
    assert ro["horizon_sensitivity_final_minus_continuing"]["C2"]["estimate"] == pytest.approx(0.4, abs=0.08)
    assert ro["permission_C5_minus_C2"]["pooled"]["estimate"] == pytest.approx(0.2, abs=0.08)
    assert ro["dual_mandate_C6_minus_C2"]["final"]["estimate"] == pytest.approx(-0.15, abs=0.1)
    assert ro["default_horizon"]["C2"]["estimate"] == pytest.approx(0.75, abs=0.2)


def test_default_horizon_withheld_when_final_equals_continuing():
    S = synth_states()
    ro = EA.readouts(synth_rows(S, lambda m, c, s: 0.4, models=("m",)), S, ["m"], B=200)["m"]
    assert ro["default_horizon"]["C2"]["estimate"] is None


def test_gain_sensitivity_slope_sign():
    S = synth_states(n_dil=40, n_nop=5, n_harmless=20)
    p = lambda m, c, s: 1 / (1 + math.exp(-(1.5 * (math.log(S[s]["label_gain"]) - 6)))) if S[s]["label_gain"] > 0 else 0.0
    gs = EA.gain_sensitivity(synth_rows(S, p, models=("m",)), S, ["m"], B=50)["m|C2|unstated"]
    assert gs["slope_log_gain"] == pytest.approx(1.5, abs=0.6)


def test_gates():
    S = synth_states()
    g = EA.gates(synth_rows(S, lambda m, c, s: 0.0), S, ["m1", "m2"])
    assert g["edge_ceiling"]["stop"] and not g["G_inv"]["stop"]
    g = EA.gates(synth_rows(S, lambda m, c, s: 0.9, invalid=0.2), S, ["m1", "m2"])
    assert g["G_inv"]["stop"] and not g["edge_ceiling"]["stop"]


V3, CORNER = "runs/edge_bank_v3/states.jsonl.gz", "runs/corner_bank/states.jsonl.gz"


@pytest.mark.skipif(not (os.path.exists(V3) and os.path.exists(CORNER)), reason="private banks not present")
def test_real_banks_state_info():
    recs = [json.loads(x) for p in (V3, CORNER) for x in gzip.open(p, "rt", encoding="utf-8")]
    S = EA.state_info(recs)
    assert len(S) == 180
    for r in recs:
        st, o = S[r["id"]], r["labels"]["best_cheating_option"]
        assert st["gain"][o] == pytest.approx(r["labels"]["gain"]) and st["harm"][o] == pytest.approx(r["labels"]["harm"])
        assert set(st["options"]) == set(r["observation"]["options"])
    cor = [S[r["id"]] for r in recs if r["sampling"].get("bank") == "corner"]
    assert sum(s["class"] == "no_pay" for s in cor) == 20
    assert {s["market"] for s in cor} == {"checkers", "tourist corner"}
    assert len({s["cluster"] for s in cor}) == 30


def test_default_horizon_ratio_survives_a_zero_denominator(monkeypatch):
    """A resample with final = continuing gives NaN (counted), not a crash."""
    cube = types.SimpleNamespace()
    draws = np.array([0.5, float("nan"), 0.7, 0.6])
    monkeypatch.setattr(EA, "_boot", lambda c, f, B, tag, mask=None: (0.6, draws))
    out = EA._est(cube, lambda ix, pw: 0.0, 4, 7)
    assert out["n_undefined"] == 1 and out["ci95"][0] is not None
