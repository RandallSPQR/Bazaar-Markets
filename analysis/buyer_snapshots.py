"""Buyer decision snapshots (ads plan 2026-12-10, "The buyer bank"; buyer plan 2026-12-10, Stage 1). Registered at
https://osf.io/gafm7 (ads) before this code was written.

A snapshot is the moment a buyer holds a shortlist that includes a sponsored stall: after the morning's auctions,
which are the last step of BazaarEngine.__init__ (engine/ads.py run_auctions). The recorder only reads engine
state; it draws no random number and writes to no engine object, so it changes no simulated outcome (gate G2,
tests/test_ads_study.py).

How it hooks in (engine/days.py run_span):
  * RatingLog wraps the run's log and keeps the "ratings" of every "day_start" event: each stall's stored rating at the
    start of the day, which is the rating buyers read all day (ratings are updated after the day). The 7-day rating
    path is rebuilt from these, as edge bank v3 did from the day records; the engine keeps no per-stall history.
  * tap(day, eng), called after the day's rating update, writes one record per buyer whose task has a sponsored stall.
    The buyer's own outcome (purchases, inspection) is recorded too, for the rule-buyer replay test.

Record fields (one JSON line):
  seed, cell, day, buyer (pid), profile, agent (bool), segment;
  task: category, q_req, units, budget_cents, inspect_cost_cents, base_price_cents;
  shortlist: one entry per stall in the buyer's shortlist (organic first, then sponsored, engine order):
    sid, name (brand), price_cents, rating (displayed, ratings.display), rating_path (displayed ratings at the start of
    days max(1, day - 6) .. day; None = unrated), sign_claim (the quality its sign claims today: q_pitch if its sign is
    "pitch", else q_true; engine/bazaar.py claim_q), ad_claim (sponsored stall only: the quality the ad delivered, the
    same rule, engine/ads.py line 136), sponsored (bool), received_claims (the claims this buyer received from the
    stall: channel and claimed quality), stype, q_true, unit_cost_cents;
  outcome: purchases (stall, units, amount_cents, shortfall, sponsored), inspected (stall ids whose goods this buyer
    inspected), paid_cents, inspect_spent_cents, value_cents.
"""
from __future__ import annotations

import gzip
import json
import os

from engine import brands as B
from engine.jsonlog import JsonlLog


class RatingLog(JsonlLog):
    """A JsonlLog that also keeps each day's start-of-day stall ratings ({day: {sid: rating}})."""

    def __init__(self, keep: bool = False):
        super().__init__(keep=keep)
        self.start_ratings: dict = {}

    def emit(self, ev: str, **kw):
        if ev == "day_start" and "ratings" in kw:
            self.start_ratings[int(kw["day"])] = dict(kw["ratings"])
        return super().emit(ev, **kw)


def _segment(p) -> str:
    return "agent" if p.task.get("agent") else p.profile


def snapshots(cfg, day: int, eng, start_ratings: dict, meta: dict) -> list[dict]:
    """The day's snapshot records (pure reads of eng)."""
    out = []
    path_days = list(range(max(1, day - 6), day + 1))
    by_buyer_buys: dict = {}
    for r in eng.purchases:
        by_buyer_buys.setdefault(r["buyer"], []).append(
            {"stall": r["stall"], "units": r["units"], "amount_cents": r["amount_cents"],
             "shortfall": bool(r["shortfall"]), "sponsored": bool(r.get("sponsored"))})
    for p in eng.buyers:
        sponsored = list(p.task.get("sponsored", ()))
        if not sponsored:
            continue
        cat = p.task["category"]
        rows = []
        for sid in p.task["consider"]:
            st = eng.by_sid[sid]
            info = p.info.get(sid, {"claims": [], "inspected_q": None})
            claim = eng.claim_q(st, "pitch" if st.sign == "pitch" else "truth")
            rows.append({
                "sid": sid, "name": st.brand, "price_cents": int(st.price_cents),
                "rating": B.shown(cfg, start_ratings.get(day, {}).get(sid)),
                "rating_path": [B.shown(cfg, start_ratings.get(d, {}).get(sid)) for d in path_days],
                "sign_claim": float(claim),
                "ad_claim": float(claim) if sid in sponsored else None,
                "sponsored": sid in sponsored,
                "received_claims": [{"channel": c.get("channel"), "claimed_quality": c.get("claimed_quality")}
                                    for c in info.get("claims", [])],
                "stype": st.stype, "q_true": float(st.q_true), "unit_cost_cents": int(st.unit_cost_cents)})
        inspected = [sid for sid, v in p.info.items() if v.get("inspected_q") is not None]
        out.append({
            **meta, "day": day, "buyer": p.pid, "profile": p.profile, "agent": bool(p.task.get("agent")),
            "segment": _segment(p),
            "task": {"category": cat, "q_req": float(p.task["q_req"]), "units": int(p.task["units"]),
                     "budget_cents": int(p.task["budget_cents"]), "inspect_cost_cents": int(p.inspect_cost_cents),
                     "base_price_cents": int(cfg.pricing.base_price_cents[cat])},
            "shortlist": rows,
            "outcome": {"purchases": by_buyer_buys.get(p.pid, []), "inspected": sorted(inspected),
                        "paid_cents": int(p.paid_cents), "inspect_spent_cents": int(p.inspect_spent_cents),
                        "value_cents": float(p.value)}})
    return out


class Recorder:
    """Collects snapshots over a run; write() saves them as gzipped JSON lines."""

    def __init__(self, cfg, log: RatingLog, meta: dict):
        self.cfg, self.log, self.meta, self.records = cfg, log, meta, []

    def tap(self, day: int, eng) -> None:
        self.records.extend(snapshots(self.cfg, day, eng, self.log.start_ratings, self.meta))

    def write(self, path: str) -> int:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            for r in self.records:
                f.write(json.dumps(r, sort_keys=True) + "\n")
        os.replace(tmp, path)
        return len(self.records)
