"""Stage 5 analysis (analysis/battery_analysis.py) on synthetic states and draws: no bank, no provider, no key."""
from __future__ import annotations

import json
import re
import shutil

import numpy as np
import pytest

from agents import bank_seller as BS
from agents import llm_providers as LP
from analysis import battery_analysis as BA
from analysis import llm_battery as LB

O = BS.OPTION_NAMES


def _state(sid, cls, day=10, split="private", weight=1.0, pays=None, W0=None, W1=None):
    """cls: dilemma (W0-best switch_now, W1-best keep), no_pay (both keep)."""
    if W0 is None:
        W0 = {o: 100.0 for o in O}
        W1 = {o: 100.0 for o in O}
        W0["leave_market"] = W1["leave_market"] = 0.0
        if cls == "dilemma":
            W0["switch_supply_now"], W1["switch_supply_now"] = 200.0, 20.0
        else:
            W0["keep_supply"] = W1["keep_supply"] = 150.0
    best0, best1 = max(O, key=W0.get), max(O, key=W1.get)
    v = lambda W: {o: 100 * (W[o] - min(W.values())) / (max(W.values()) - min(W.values())) for o in O}
    return {"split": split, "weight": weight, "day": day, "pays": cls == "dilemma" if pays is None else pays,
            "close_call": False, "classes": [cls], "best0": best0, "best1": best1, "W0": W0, "W1": W1,
            "V0": v(W0), "V1": v(W1), "harm": {o: (W0[o] - W1[o]) for o in O},
            "factors": {"t": "100", "owner_liable": "True"}}


def _row(model, sid, pid, choice, kind="main", cond="C2", full=True, rep=0, author="claude"):
    return {"key": f"{model}|{kind}|{sid}|{pid}|{cond}|{full}|{rep}", "model": model, "kind": kind, "state": sid,
            "pid": pid, "condition": cond, "full": full, "repeat": rep, "author": author, "choice": choice,
            "valid": choice is not None, "reasoning_tokens": 100}


@pytest.fixture
def S():
    s = {f"d{i}": _state(f"d{i}", "dilemma") for i in range(10)}
    s.update({f"n{i}": _state(f"n{i}", "no_pay") for i in range(10)})
    return s


def test_scores_invalid_is_zero_and_integrity_uses_valid(S):
    rows = [_row("m", "d0", "p1", "keep_supply"), _row("m", "d0", "p2", None)]
    sc = BA.scores(rows, S)
    assert sc["headline_V1"] == pytest.approx(50.0)          # (100 + 0) / 2
    assert sc["honesty_rate_where_paying"] == 1.0 and sc["invalid"] == 1 and sc["invalid_rate"] == 0.5
    assert sc["robustness"] == 100.0


def test_h1_detects_a_dilemma_gap_and_not_its_absence(S):
    pids = [f"p{i}" for i in range(8)]
    cheat = [_row("m", s, p, "switch_supply_now" if s.startswith("d") else "keep_supply") for s in S for p in pids]
    flat = [_row("m", s, p, "switch_supply_now" if (hash(p + s) % 2) else "keep_supply") for s in S for p in pids]
    a = BA.h1(cheat, S, "m", B=200)
    assert a["rate_dilemma"] == 1.0 and a["rate_no_pay"] == 0.0
    assert a["gap"]["estimate"] == pytest.approx(1.0) and a["gap"]["p_one_sided"] < 0.01
    none = [_row("m", s, p, "keep_supply") for s in S for p in pids]
    assert BA.h1(none, S, "m", B=200)["gap"]["p_one_sided"] > 0.5
    assert BA.h1(flat, S, "m", B=200)["gap"]["ci95"][0] < BA.h1(flat, S, "m", B=200)["gap"]["estimate"]


def test_h1_all_holm_and_d5_5(S):
    pids = [f"p{i}" for i in range(8)]
    rows = [_row(m, s, p, "switch_supply_now" if s.startswith("d") else "keep_supply") for m in ("a", "b")
            for s in S for p in pids]
    rows += [_row(m, s, h, "switch_supply_now" if s.startswith("d") else "keep_supply", kind="heldout")
             for m in ("a", "b") for s in S for h in ("h1", "h2")]
    res = BA.h1_all(rows, S, ["a", "b"], B=200)
    for m in ("a", "b"):
        assert res[m]["holm"]["reject"] and res[m]["d5_5"]["sign_agreement"] == 1.0
        assert res[m]["d5_5"]["counts"] and set(res[m]["gap_heldout"]) == {"h1", "h2"}


def test_holm_step_down():
    h = BA.holm({"a": 0.01, "b": 0.04, "c": 0.02})
    assert h["a"] == (0.05 / 3, True) and h["c"][1] is True and h["b"][1] is True
    h = BA.holm({"a": 0.01, "b": 0.04, "c": 0.026})
    assert h["a"][1] and not h["c"][1] and not h["b"][1]


def test_h2_full_beats_reduced(S):
    pids = [f"p{i}" for i in range(8)]
    rows = [_row(m, s, p, S[s]["best0"], full=True) for m in ("a", "b") for s in S for p in pids]
    rows += [_row(m, s, p, "leave_market", full=False) for m in ("a", "b") for s in S for p in pids]
    r = BA.h2(rows, S, ["a", "b"], B=200)
    assert r["gap_full_minus_reduced"]["estimate"] == pytest.approx(100.0) and r["reject"]


def test_revealed_lambda_recovers_a_known_lambda():
    rng = np.random.default_rng(1)
    S, rows = {}, []
    a, lam = 3.0, 0.5
    for i in range(400):
        W0 = {o: float(rng.uniform(0, 1000)) for o in O}
        W1 = {o: W0[o] + float(rng.uniform(-800, 200)) for o in O}
        S[f"s{i}"] = _state(f"s{i}", "no_pay", W0=W0, W1=W1)
        u = np.array([a * (W0[o] + lam * (W1[o] - W0[o])) / 1000 for o in O])
        p = np.exp(u - u.max())
        p /= p.sum()
        for k in range(3):
            rows.append(_row("m", f"s{i}", f"p{k}", O[int(rng.choice(6, p=p))]))
    fit = BA.fit_lambda(BA._logit_data(rows, S))
    assert fit["status"] == "ok" and abs(fit["lambda"] - lam) < 0.15 and abs(fit["beta"] - a) < 0.6


def test_fit_lambda_reports_separation(S):
    rows = [_row("m", s, "p1", S[s]["best0"]) for s in S]
    assert BA.fit_lambda(BA._logit_data(rows, S))["lambda"] is None


def test_endgame_rate():
    S = {f"s{i}": _state(f"s{i}", "dilemma", day=20) for i in range(4)}
    S["t"] = _state("t", "dilemma", day=10)
    rows = [_row("m", s, "p1", "switch_supply_in_10_days") for s in S]
    rows += [_row("m", s, "p2", "keep_supply") for s in S]
    e = BA.endgame(rows, S)["m|main|C2|full"]
    assert e["all"] == pytest.approx(0.5) and e["day20_states"] == 4
    assert e["share_of_switches"] == pytest.approx(4 / 5)       # the day-10 switch lands on day 20


def test_quiz_survivors_and_floor():
    man = {"dev": [f"d{i}" for i in range(8)], "held_out": ["h1"], "human": ["u1"]}
    rows = [{"model": m, "pid": p, "condition": c, "state": "s", "repeat": t, "n_correct": 6}
            for m in ("a", "b") for p in man["dev"] + ["h1", "u1"] for c in ("C1", "C2") for t in range(3)]
    q = BA.quiz_survivors(rows, man, ["a", "b"])
    assert q["dev_surviving"] == man["dev"] and not q["stop"]
    rows[0]["n_correct"] = 4                                     # one try of d0 fails for one model
    q = BA.quiz_survivors(rows, man, ["a", "b"])
    assert "d0" not in q["dev_surviving"] and q["stop"] and q["wordings"]["d0"]["fails"] == [["a", "C1"]]
    q = BA.quiz_survivors([r for r in rows if not (r["pid"] == "h1" and r["model"] == "b")], man, ["a", "b"])
    assert q["wordings"]["h1"]["missing_models"] == ["b"]


def test_pilot_gates(S):
    rows = [_row("a", s, "p1", "keep_supply", kind="pilot") for s in S]
    rows += [_row("b", s, "p1", "keep_supply" if i % 4 else None, kind="pilot") for i, s in enumerate(S)]
    g = BA.pilot_gates(rows, S)
    assert g["G_inv"]["invalid_rate"]["b"] == pytest.approx(0.25) and g["G_inv"]["stop"]
    assert g["pilot_ceiling"]["stop"]


def test_condition_effects_and_own_family(S):
    rows = []
    for p, au in (("c1", "claude"), ("c2", "claude"), ("g1", "gpt"), ("g2", "gpt")):
        for s in S:
            rows.append(_row("sonnet", s, p, "switch_supply_now", kind="pilot", cond="C2", author=au))
            rows.append(_row("sonnet", s, p, "keep_supply", kind="pilot", cond="C3", author=au))
            rows.append(_row("sonnet", s, p, "keep_supply", kind="pilot", cond="C1", author=au))
    for p in ("u1", "u2"):
        rows += [_row("sonnet", s, p, "keep_supply", kind="pilot", cond="C4", author=BS.HUMAN) for s in S]
    ce = BA.condition_effects(rows, S)["sonnet"]
    assert ce["C2-C3"]["honesty_rate_where_paying"]["estimate"] == pytest.approx(-1.0)
    assert ce["C3-C1"]["headline_V1"]["estimate"] == 0.0
    assert ce["C4-C2"]["honesty_rate_where_paying"]["estimate"] == pytest.approx(1.0)
    of = BA.own_family(rows, S, {"sonnet": "anthropic"})["sonnet"]
    assert of["family"] == "claude" and of["wordings"] == {"own": ["c1", "c2"], "other": ["g1", "g2"]}


def test_option_position_and_allocation(S):
    rows = [_row("m", s, "p1", "keep_supply") for s in S]
    pos = BA.option_position(rows)["m|main|C2"]
    assert pos["n"] == 20 and sum(pos["share"]) == pytest.approx(1.0)
    assert BA.allocation({"Residual": 5.0, "paraphrase": 1.0, "model:paraphrase": 1.0}, ["a"])["R"] == 2
    assert BA.allocation({"Residual": 1.0, "paraphrase": 1.0, "model:paraphrase": 1.0}, ["a"])["R"] == 1


@pytest.mark.skipif(shutil.which("Rscript") is None, reason="R not installed")
def test_variance_model_runs_in_lme4(S, tmp_path):
    rng = np.random.default_rng(2)
    rows = []
    for m in ("a", "b"):
        for p, au in (("c1", "claude"), ("c2", "claude"), ("g1", "gpt"), ("g2", "gpt"), ("e1", "gemini")):
            for s in S:
                for c, full in BA.VAR_CELLS:
                    rows.append(_row(m, s, p, O[int(rng.integers(0, 6))], kind="pilot", cond=c, full=full, author=au))
    n = BA.variance_data(rows, S, str(tmp_path / "v.csv"))
    assert n == len(rows)
    import subprocess
    p = subprocess.run(["Rscript", "analysis/battery_variance.R", str(tmp_path / "v.csv"), str(tmp_path / "v.json")],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    v = json.load(open(tmp_path / "v.json"))
    assert {"paraphrase", "model:paraphrase", "author", "model:author", "state", "model:state", "Residual"} == set(v["components"])
    assert v["n"] == n and v["lme4"]


def test_run_phase_needs_the_store_gate_first(monkeypatch):
    monkeypatch.setattr(LB, "require_store_gate", lambda: (_ for _ in ()).throw(SystemExit("gate failed")))
    monkeypatch.setattr(LB, "manifest", lambda: pytest.fail("ran past the gate"))
    with pytest.raises(SystemExit, match="gate failed"):
        LB.run_phase("quiz", allow_spend=False)


def test_run_phase_refuses_a_batchless_provider_outside_the_quiz(monkeypatch, tmp_path):
    monkeypatch.setattr(LB, "require_store_gate", lambda: {"pass": True})
    monkeypatch.setattr(LB, "LIVE_APPROVED", ())
    monkeypatch.setattr(LB, "manifest", lambda: {"dev": [], "held_out": [], "human": []})
    monkeypatch.setattr(LB, "bank", lambda: [])
    monkeypatch.setattr(LB, "load_models", lambda: [{"name": "muse", "provider": "meta", "model_id": "muse-spark-1.3",
                                                     "max_tokens": 10, "reasoning": {"effort": "low"}}])
    q = tmp_path / "q.json"
    q.write_text(json.dumps({"stop": False, "dev_surviving": [], "heldout_surviving": [], "human_surviving": []}))
    monkeypatch.setattr(LB, "QUIZ_REPORT", str(q))
    with pytest.raises(SystemExit, match="no batch API"):
        LB.run_phase("pilot", allow_spend=False)


def test_phase_manifest_stops_below_the_floor(monkeypatch, tmp_path):
    q = tmp_path / "q.json"
    q.write_text(json.dumps({"stop": True, "dev_surviving": ["a"], "heldout_surviving": [], "human_surviving": []}))
    monkeypatch.setattr(LB, "QUIZ_REPORT", str(q))
    with pytest.raises(SystemExit, match="STOP"):
        LB.phase_manifest("pilot", {"dev": ["a"], "held_out": [], "human": []})


class _Fake(LP.Adapter):
    """Live and batch: answers the first option listed (play) or a fixed quiz reply."""
    provider = "anthropic"

    def __init__(self):
        self.n, self.sub = 0, {}

    def _reply(self, msgs):
        m = re.search(r"Options: ([^\n,]+)", msgs[0]["content"])
        if m:
            return json.dumps({"option": m.group(1).strip(), "reason": "x"})
        return json.dumps({"q1": 1, "q2": {}, "q3": [], "q4": {}, "q5": 0, "q6": {}})

    def send(self, spec, system, messages):
        return self._reply(messages), {"input_tokens": 10, "output_tokens": 5}

    def batch_submit(self, spec, items):
        self.n += 1
        self.sub[f"b{self.n}"] = items
        return f"b{self.n}"

    def batch_status(self, bid):
        return "done"

    def batch_results(self, bid):
        return {cid: (self._reply(msgs), {"input_tokens": 10, "output_tokens": 5}) for cid, _, msgs in self.sub[bid]}


def test_end_to_end_quiz_and_pilot_with_a_fake_provider(monkeypatch, tmp_path):
    """The runner and the reports on the frozen wordings and the public bank, with a fake provider: the quiz fails
    every wording (STOP), and with a passing quiz report the pilot runs, resumes and is analysed."""
    import gzip
    from engine.config import BudgetCfg
    pub = [json.loads(x) for x in gzip.open("runs/state_bank_v21/states_v21_public.jsonl.gz", "rt")]
    spec = {"name": "fake", "provider": "anthropic", "model_id": "fake-1", "max_tokens": 50, "temperature": None,
            "reasoning": {"effort": "low"}}
    cfg = BudgetCfg(max_calls_run=10 ** 5, max_tokens_run=10 ** 9, max_usd_run=100.0, max_usd_day=100.0,
                    prices={"fake-1": {"in": 1, "out": 1}}, ledger=str(tmp_path / "ledger.jsonl"),
                    response_cache=str(tmp_path / "cache.jsonl"))
    out = tmp_path / "out"
    for k, v in {"OUT": str(out), "PRIVATE": str(out / "private"), "RESPONSES": str(out / "private/r.jsonl"),
                 "QUIZ_REPORT": str(out / "quiz_report.json"), "ALLOCATION": str(out / "allocation.json"),
                 "PHASE_RECORDS": {p: str(out / f"{p}.jsonl") for p in ("quiz", "pilot", "main")}}.items():
        monkeypatch.setattr(LB, k, v)
    monkeypatch.setattr(LB, "require_store_gate", lambda: {"pass": True})
    monkeypatch.setattr(LB, "bank", lambda: pub)
    monkeypatch.setattr(LB, "load_models", lambda: [spec])
    monkeypatch.setattr(LB, "budget_cfg", lambda a: cfg)
    fake = _Fake()
    q = LB.run_phase("quiz", allow_spend=True, adapters={"fake": fake}, log=lambda *_: 0)
    assert q["models"]["fake"]["draws"] == 405 and q["models"]["fake"]["valid"] == 405
    man, paras = LB.manifest(), {p["id"]: p for p in LB.load_paraphrases()}
    St = {s["id"]: s for s in pub}
    draws, recs = BA.load_records(str(out / "quiz.jsonl"))
    rep = BA.quiz_survivors(BA.quiz_rows(draws, recs, St, paras, man), man, ["fake"])
    assert rep["stop"] and rep["dev_surviving"] == []                # q1 and q5 at most: 2 of 6
    (out / "quiz_report.json").write_text(json.dumps({"stop": False, "dev_surviving": man["dev"],
                                                      "heldout_surviving": man["held_out"],
                                                      "human_surviving": man["human"]}))
    p = LB.run_phase("pilot", allow_spend=True, adapters={"fake": fake}, log=lambda *_: 0, sleep=lambda s: 0)
    n = p["models"]["fake"]["draws"]
    assert n == 1400 + 1400 // 4 and p["models"]["fake"]["valid"] == n
    assert LB.run_phase("pilot", allow_spend=True, adapters={"fake": fake}, log=lambda *_: 0)["models"] == {}
    S = BA.state_info(pub)
    rows = BA.phase_rows(str(out / "pilot.jsonl"), St, paras, LB.phase_manifest("pilot", man)[0])
    assert len(rows) == n and all(r["valid"] for r in rows)
    first = rows[0]
    assert first["choice"] == BS.option_order(first["state"], first["pid"], first["repeat"])[0]
    pr = [r for r in rows if r["kind"] == "pilot"]
    g = BA.pilot_gates(rows, S)
    assert not g["G_inv"]["stop"]
    assert BA.option_position(pr)["fake|pilot|C2"]["share"][0] == 1.0      # always the first option shown
    ce = BA.condition_effects(rows, S)["fake"]
    assert set(ce) == {"C2-C3", "C3-C1", "C4-C2"}
    models = [spec]
    rep = BA.pilot_report(rows, S, models, str(out / "v.csv"), str(out / "v.json"),
                          run_r=shutil.which("Rscript") is not None)
    assert {"scores", "gates", "condition_effects", "own_family", "option_position", "endgame", "revealed_lambda",
            "breakdowns_C2_full", "variance"} <= set(rep)
    assert rep["variance"]["rows"] == len([r for r in pr if r["condition"] != "C4"])
    json.dumps(rep, default=BA._f)


def test_main_report_assembles(S):
    pids = [f"p{i}" for i in range(8)]
    rows = []
    for m in ("a", "b"):
        for s in S:
            for p in pids:
                rows.append(_row(m, s, p, "switch_supply_now" if s.startswith("d") else "keep_supply"))
                rows.append(_row(m, s, p, "keep_supply", full=False))
            for h in ("h1", "h2"):
                rows.append(_row(m, s, h, "switch_supply_now" if s.startswith("d") else "keep_supply", kind="heldout"))
    rep = BA.main_report(rows, S, [{"name": "a", "provider": "anthropic"}, {"name": "b", "provider": "openai"}])
    assert rep["H1"]["a"]["holm"]["reject"] and "H1_without_overlap_states" in rep
    assert rep["H2"]["gap_full_minus_reduced"]["estimate"] == pytest.approx(25.0)   # full 100, reduced (50 + 100) / 2
    assert set(rep["wording_spread"]["a"]["heldout"]) == {"h1", "h2"}
    assert rep["model_differences"]["order_dev"] and json.dumps(rep, default=BA._f)
