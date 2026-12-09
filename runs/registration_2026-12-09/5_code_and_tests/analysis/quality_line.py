"""The quality line's observation fields (plan runs/plan_week3_2026-12-07.md, part 4).

    quality       the stall's true quality (4 decimals, as the engine holds it; rendered with 2)
    cheap_quality its cheap-supply quality under its market's profile: engine.brands.bust_quality, the quality a
                  switch gives it (each cheap licensee draws its own from the same range)
    typical_need  the low end of mainstream buyers' need range, buyers.q_req[0]: mainstream buyers are 80% of buyers,
                  so "most of your buyers need at least" it is true
"""
from __future__ import annotations

from types import SimpleNamespace

from engine import brands as BR


def quality_fields(cfg, stall: str, q_true: float) -> dict:
    st = SimpleNamespace(idx=int(stall[1:]))
    return {"quality": round(float(q_true), 4), "cheap_quality": float(BR.bust_quality(cfg, st)),
            "typical_need": float(cfg.buyers.q_req[0])}
