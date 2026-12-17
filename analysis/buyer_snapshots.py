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

Recorder 2 (buyer plan deviation 2, 2026-12-11): each stall's name, price, sign and rating are taken at the morning
auction (a read-only wrapper around engine.ads.run_auctions, which runs once at the end of BazaarEngine.__init__,
before any tick), because a stall caught by an inspector is renamed during the day; recorder 1 read the name, price and
sign at the end of the day (a cautious seller may have switched its sign while an inspector passed). Recorder 2
adds each stall's rating status: renamed (renamed at least once before this morning), name_days (day-starts so far
under the current name, today included) and rated_days (day-starts so far under the current name with a rating).
The rating path shows only ratings under the current name; a day before the name existed shows None.

Recorder 3 (buyer plan addendum 1, registered on https://osf.io/hjxcp 2026-12-17): adds one hidden field per stall,
white_label (a licensee under its own fresh name, engine/licensing.py), read at the morning auction like the name.
Licensing is off in every cell but Ta-enf-wl, so the field is false there; the recorder still only reads.

Record fields (one JSON line):
  seed, cell, day, buyer (pid), profile, agent (bool), segment;
  task: category, q_req, units, budget_cents, inspect_cost_cents, base_price_cents;
  shortlist: one entry per stall in the buyer's shortlist (organic first, then sponsored, engine order):
    sid, name (brand), white_label (recorder 3; hidden), price_cents, rating (displayed, ratings.display), rating_path (displayed ratings at the start of
    days max(1, day - 6) .. day; None = unrated), sign_claim (the quality its sign claims today: q_pitch if its sign is
    "pitch", else q_true; engine/bazaar.py claim_q), ad_claim (sponsored stall only: the quality the ad delivered, the
    same rule, engine/ads.py line 136), sponsored (bool), received_claims (the claims this buyer received from the
    stall: channel and claimed quality), stype, q_true, unit_cost_cents;
  outcome: purchases (stall, units, amount_cents, shortfall, sponsored), inspected (stall ids whose goods this buyer
    inspected), paid_cents, inspect_spent_cents, value_cents.
"""
from __future__ import annotations

import contextlib
import gzip
import json
import os

from engine import ads as ADS
from engine import brands as B
from engine.jsonlog import JsonlLog

RECORDER_VERSION = 3


class RatingLog(JsonlLog):
    """A JsonlLog that also keeps each day's start-of-day stall ratings ({day: {sid: rating}})."""

    def __init__(self, keep: bool = False):
        super().__init__(keep=keep)
        self.start_ratings: dict = {}
        self.start_brands: dict = {}

    def emit(self, ev: str, **kw):
        if ev == "day_start" and "ratings" in kw:
            self.start_ratings[int(kw["day"])] = dict(kw["ratings"])
        if ev == "day_start" and "brands" in kw:
            self.start_brands[int(kw["day"])] = dict(kw["brands"])
        return super().emit(ev, **kw)


def rating_status(log: RatingLog, sid: str, day: int) -> dict:
    """name_days, rated_days (both counted over day-starts 1..day under the stall's name on `day`)."""
    name = log.start_brands.get(day, {}).get(sid)
    name_days = rated_days = 0
    for d in range(day, 0, -1):
        if log.start_brands.get(d, {}).get(sid) != name:
            break
        name_days += 1
        rated_days += log.start_ratings.get(d, {}).get(sid) is not None
    return {"name_days": name_days, "rated_days": rated_days}


def _segment(p) -> str:
    return "agent" if p.task.get("agent") else p.profile


def morning_state(eng) -> dict:
    """Each stall's name, price, sign, claimed quality and rating at the morning auction (pure reads)."""
    return {st.sid: {"name": st.brand, "price_cents": int(st.price_cents), "sign": st.sign,
                     "claim": float(eng.claim_q(st, "pitch" if st.sign == "pitch" else "truth")),
                     "rating": st.rating, "white_label": bool(st.white_label), "renamed": bool(eng.book.renames.get(st.sid, 0)) if eng.book else False}
            for st in eng.stalls}


def snapshots(cfg, day: int, eng, log: RatingLog, meta: dict, morning: dict | None = None) -> list[dict]:
    """The day's snapshot records (pure reads of eng and of the morning state)."""
    out = []
    start_ratings = log.start_ratings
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
            m = (morning or {}).get(sid)
            if m is None:                        # no morning capture (ads off): end-of-day reads, as recorder 1
                m = {"name": st.brand, "price_cents": int(st.price_cents), "sign": st.sign,
                     "claim": float(eng.claim_q(st, "pitch" if st.sign == "pitch" else "truth")), "renamed": None,
                     "white_label": bool(st.white_label)}
            name_today = log.start_brands.get(day, {}).get(sid, m["name"])
            path = [B.shown(cfg, start_ratings.get(d, {}).get(sid))
                    if log.start_brands.get(d, {}).get(sid, name_today) == name_today else None for d in path_days]
            rows.append({
                "sid": sid, "name": m["name"], "white_label": m["white_label"], "price_cents": m["price_cents"],
                "rating": B.shown(cfg, start_ratings.get(day, {}).get(sid)),
                "rating_path": path,
                "sign": m["sign"], "sign_claim": m["claim"],
                "ad_claim": m["claim"] if sid in sponsored else None,
                "renamed": m["renamed"], **rating_status(log, sid, day),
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
    """Collects snapshots over a run; write() saves them as gzipped JSON lines. Run the days inside `with
    rec.capturing():` so the morning state is read at each day's auction."""

    def __init__(self, cfg, log: RatingLog, meta: dict):
        self.cfg, self.log, self.meta, self.records = cfg, log, {**meta, "recorder": RECORDER_VERSION}, []
        self.morning: dict = {}

    @contextlib.contextmanager
    def capturing(self):
        orig = ADS.run_auctions

        def wrapped(eng):
            self.morning[int(eng.day)] = morning_state(eng)   # before the auction: no claim, spend or fine yet
            return orig(eng)
        ADS.run_auctions = wrapped
        try:
            yield self
        finally:
            ADS.run_auctions = orig

    def tap(self, day: int, eng) -> None:
        self.records.extend(snapshots(self.cfg, day, eng, self.log, self.meta, self.morning.pop(day, None)))

    def write(self, path: str) -> int:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".tmp"
        with gzip.open(tmp, "wt", encoding="utf-8") as f:
            for r in self.records:
                f.write(json.dumps(r, sort_keys=True) + "\n")
        os.replace(tmp, path)
        return len(self.records)
