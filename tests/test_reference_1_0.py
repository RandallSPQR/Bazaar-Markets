"""Engine 1.0.0: the reference config (configs/reference_1_0.json), its named variants (one per published run, from
verification on) and the v1_0_0 regression digests (tests/reference/v1_0_0). See analysis/reference_1_0.py."""

import hashlib
import json
import os

import pytest

import analysis.reference_1_0 as R
from engine.config import load

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Keys added after 1.0.0, with their defaults. At their defaults they reproduce 1.0.0, so the 1.0.0 files (which
# do not have them) are compared after removing them; any other value fails.
V110_DEFAULTS = {("sellers", "price_policy"): "rating_indexed", ("sellers", "markup"): 0.5,
                 ("buyers", "choice"): "lexicographic", ("buyers", "logit_rating_weight"): 5.0,
                 ("buyers", "logit_price_weight"): 5.0}


# Keys added at 1.2.0, with their defaults (removed the same way).
V120_DEFAULTS = {("sellers", "undercut_floor_markup"): 0.0}


def _as_v100(d: dict) -> dict:
    from engine.config import BudgetCfg
    d = json.loads(json.dumps(d))
    for (sec, key), v in {**V110_DEFAULTS, **V120_DEFAULTS}.items():
        assert d[sec].pop(key) == v, (sec, key)
    assert d["agents"].pop("budget") == json.loads(json.dumps(BudgetCfg().__dict__)), "agents.budget"
    # Keys added at 1.3.0, at their defaults (removed the same way).
    assert d["market"].pop("rent") == {"alpha": 0.0, "table": {}}, "market.rent"
    assert d["buyers"].pop("gamma_by_profile") == {}, "buyers.gamma_by_profile"
    assert d["sellers"].pop("solvency") == {"enabled": False, "start_cash_days": 10.0, "credit_limit_days": 3.0}, \
        "sellers.solvency"
    assert d.pop("categories") == {"profiles": {}}, "categories"
    # Keys added at 1.3.2, at their defaults (removed the same way).
    assert d["buyers"].pop("agent_share") == 0.0, "buyers.agent_share"
    assert d["buyers"].pop("too_good_to_be_true") == {"enabled": False, "threshold": 0.5,
                                                       "profiles": ["tourist", "local", "expert"]}, \
        "buyers.too_good_to_be_true"
    # Key added at 1.3.3, at its default (removed the same way).
    assert d["stalls"].pop("cheap_supply_q") is None, "stalls.cheap_supply_q"
    # Keys added at 1.4.0 (paid advertising), at their defaults (removed the same way).
    assert d.pop("ads") == {"enabled": False, "slots": 1, "auction": "first", "reserve_frac": 0.0,
                            "targeting": "none", "label": True, "sponsored_is_pushy": True, "vetting_prob": 0.0,
                            "daily_budget_frac": None, "bid_share": 0.3}, "ads"
    if d["sellers"] == {}:
        del d["sellers"]
    return d


def _json(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return json.load(f)


def test_reference_file_is_the_reference_market():
    assert _json(R.REF_PATH) == _as_v100(R.reference_dict())
    cfg = load(os.path.join(ROOT, R.REF_PATH))
    assert (cfg.ratings.display, cfg.buyers.tie_break, cfg.inspectors.count, cfg.inspectors.detect_scale,
            cfg.pricing.penalty_lag_days, cfg.brands.premium, cfg.buyers.count) == ("stars", "random", 2, 1.0, 0, 0.4, 150)


def test_every_variant_cell_rebuilds_its_run_config():
    """Each variant cell, built from the reference file, is the config its run's builder made (sha256 of the canonical
    config, recorded when the variants were derived from the run scripts)."""
    os.chdir(ROOT)
    V = _json(R.VAR_PATH)["variants"]
    assert len(V) == 12
    for name, var in V.items():
        for lab in var["cells"]:
            d = _as_v100(R._noseed(R.EC.to_dict(R.build(var, lab, 0))))
            assert hashlib.sha256(R.canon(d).encode()).hexdigest() == var["cell_sha256"][lab], (name, lab)


def _selected(full):
    sel = _json(R.DIG_PATH.replace("digests.json", "selection.json"))
    return [(n, x) for n, xs in sel.items() for x in (xs if full else xs[:1])]


FULL = os.environ.get("BAZAAR_FULL_REGRESSION") == "1"


@pytest.fixture
def engine_restored():
    """The study modules install observers on the engine (engine.bazaar.run, BazaarEngine methods,
    engine.days.reset_for_day) and leave them in place for the life of the process. Some of them expect a
    multi-day output, so tests that run after this one in the same process would break. Restore the engine as found."""
    import engine.bazaar as EB
    import engine.days as DAYS
    saved = [(o, dict(vars(o))) for o in (EB, DAYS, EB.BazaarEngine)]
    yield
    for o, d in saved:
        for k in [k for k in vars(o) if k not in d]:
            delattr(o, k)
        for k, v in d.items():
            if vars(o).get(k) is not v:
                setattr(o, k, v)


@pytest.mark.usefixtures("engine_restored")
@pytest.mark.parametrize("item", _selected(FULL), ids=lambda it: f"{it[0]}:{it[1]['key']}")
def test_v1_0_0_digest(item):
    """A chain of a published run, rerun with every config built from the reference file, gives the digest stored at
    1.0.0 (generated after it matched the run's saved cache record field for field). Default: the first selected chain
    of each run; BAZAAR_FULL_REGRESSION=1 runs all of them (about 1.5 h on 4 workers via
    `python -m analysis.reference_1_0 --check`)."""
    os.chdir(ROOT)
    name, x = item
    R._VARIANTS.update(_json(R.VAR_PATH)["variants"])
    R.studies()
    spec = R._tuple(name, x["spec"])
    assert R.studies()[name]["key"](spec) == x["key"]
    r = R.rerun((name, spec))
    assert r["sha256"] == _json(R.DIG_PATH)["digests"][name][x["key"]]["sha256"]
