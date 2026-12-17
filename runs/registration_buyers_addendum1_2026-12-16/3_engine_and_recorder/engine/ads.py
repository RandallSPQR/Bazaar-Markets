"""Paid advertising (engine 1.4.0; spec docs/spec_engine_1_4_0.md, approved by Randall 2026-12-08).

Off by default (ads.enabled false): nothing here runs, no stream is drawn, and runs reproduce 1.3.3 byte for byte.

When on (choice_set demand only; walk mode is a config error, Q6):
  * Bids. Each morning, after prices are set, every stall in the market posts a bid per impression in cents by the
    placeholder rule (Q7): bid = ads.bid_share x conversion x margin x mean units, where
      conversion = (sponsored sales + 1) / (sponsored impressions + 2) over the stall's last 7 days,
      margin     = price today - the stall's cost basis (its unit cost at its first bid, kept after a bust-out, so a
                   busted genuine stall's bid no longer reflects its cost),
      mean units = the mean of buyers.units.
    Honest rule (every stall except deceptive-type stalls and cheap licensees): the same bid on every segment.
    Deceptive rule: the same formula on its own margin; with targeting "profile" it bids only on segments that do not
    inspect: tourists and agent shoppers. Segments (Q3): tourist, local, expert, and agent (agent shoppers, who are
    locals but see the agent bid).
  * Impressions. For each buyer in buyer order, ads.slots auctions are run among the stalls of its category that are
    in the market, not already in its set, bid at least the reserve (and more than 0) on its segment, and whose spend
    today plus the bid stays within the daily budget. First price (Q1, default): the winner pays its bid; second
    price: the larger of the next bid and the reserve. Ties: default_rng([day root, 59, buyer index]), drawn only on
    a tie. The winner is added on top of the organic set (Q2: a shortlist of consider + slots).
  * Vetting (Q4, Q5): vetting only. A winner whose sign claims more than its true quality is caught with probability
    ads.vetting_prob, from default_rng([day root, 60, buyer index]) (drawn only when 0 < vetting_prob < 1): it pays
    the same fine as an inspector catch (no closure), the impression is not shown and not charged, and the slot stays
    empty for that buyer.
  * The ad's claim. A shown impression delivers one message with the stall's current claim (pitch if its sign is
    "pitch", else truth) on channel "ad" when ads.label is true (disclosure), or "sign" when it is false. With
    ads.sponsored_is_pushy (and the label), rule-based locals treat the "ad" channel as pushy.
"""
from __future__ import annotations

import math

import numpy as np

SEGMENTS = ("tourist", "local", "expert", "agent")
NON_INSPECTING = ("tourist", "agent")
AUCTIONS = ("first", "second")
TARGETING = ("none", "profile")
TIE_STREAM, VET_STREAM = 59, 60
HIST_DAYS = 7


def on(cfg) -> bool:
    return bool(cfg.ads.enabled)


def validate(cfg) -> None:
    a = cfg.ads
    if not isinstance(a.enabled, bool):
        raise ValueError(f"ads.enabled must be true or false, got {a.enabled!r}")
    if not a.enabled:
        return
    if cfg.buyers.demand_mode != "choice_set":
        raise ValueError("ads.enabled needs buyers.demand_mode = choice_set (ads are rejected in walk mode)")
    if isinstance(a.slots, bool) or int(a.slots) != a.slots or a.slots < 1:
        raise ValueError(f"ads.slots must be an integer >= 1, got {a.slots!r}")
    if a.auction not in AUCTIONS:
        raise ValueError(f"ads.auction must be one of {AUCTIONS}, got {a.auction!r}")
    if a.targeting not in TARGETING:
        raise ValueError(f"ads.targeting must be one of {TARGETING}, got {a.targeting!r}")
    for k in ("label", "sponsored_is_pushy"):
        if not isinstance(getattr(a, k), bool):
            raise ValueError(f"ads.{k} must be true or false, got {getattr(a, k)!r}")
    for k, lo, hi in (("reserve_frac", 0.0, math.inf), ("vetting_prob", 0.0, 1.0), ("bid_share", 0.0, math.inf)):
        v = getattr(a, k)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or not lo <= v <= hi:
            raise ValueError(f"ads.{k} must be a finite number in [{lo}, {hi}], got {v!r}")
    b = a.daily_budget_frac
    if b is not None and (isinstance(b, bool) or not isinstance(b, (int, float)) or not math.isfinite(b) or b < 0):
        raise ValueError(f"ads.daily_budget_frac must be null or a finite number >= 0, got {b!r}")


def segment(p) -> str:
    """A buyer's ad segment: its profile, or "agent" for an agent shopper (Q3)."""
    return "agent" if p.task.get("agent") else p.profile


def deceptive_rule(st) -> bool:
    return st.stype == "deceptive" or (st.licensed_from is not None and st.licence == "cheap")


def conversion(st) -> float:
    imp = sum(h["impressions"] for h in st.ad_hist[-HIST_DAYS:])
    sales = sum(h["sales"] for h in st.ad_hist[-HIST_DAYS:])
    return (sales + 1) / (imp + 2)


def rule_bids(cfg, st) -> dict:
    """{segment: bid in cents} by the placeholder rule (Q7). Sets the stall's cost basis at its first bid."""
    if st.ad_cost_basis_cents is None:
        st.ad_cost_basis_cents = int(st.unit_cost_cents)
    units = (cfg.buyers.units[0] + cfg.buyers.units[1]) / 2
    margin = max(0, st.price_cents - st.ad_cost_basis_cents)
    bid = int(round(float(cfg.ads.bid_share) * conversion(st) * margin * units))
    if deceptive_rule(st) and cfg.ads.targeting == "profile":
        return {g: (bid if g in NON_INSPECTING else 0) for g in SEGMENTS}
    return {g: bid for g in SEGMENTS}


def run_auctions(eng) -> dict:
    """The day's bids and auctions (called once, at the end of BazaarEngine.__init__). Adds each buyer's sponsored
    stall to its set, charges spend, delivers the ad's claim, applies vetting. Returns the day's ad log."""
    cfg, root = eng.cfg, eng.root
    a = cfg.ads
    live = [st for st in eng.stalls if st.exited_day is None]
    bids = {st.sid: rule_bids(cfg, st) for st in live}
    by_cat: dict = {}
    for st in live:
        by_cat.setdefault(st.category, []).append(st)
    spent = {st.sid: 0 for st in live}
    vp = float(a.vetting_prob)
    log = {"bids": {sid: dict(b) for sid, b in bids.items()}, "impressions": [], "vetted": []}
    for j, p in enumerate(eng.buyers):
        cat, seg = p.task["category"], segment(p)
        base = cfg.pricing.base_price_cents[cat]
        reserve = int(math.ceil(float(a.reserve_frac) * base))
        cap = None if a.daily_budget_frac is None else float(a.daily_budget_frac) * base
        members = set(p.consider)
        for _ in range(int(a.slots)):
            cands = [st for st in sorted(by_cat.get(cat, []), key=lambda s: s.idx)
                     if st.sid not in members and bids[st.sid][seg] > 0 and bids[st.sid][seg] >= reserve
                     and (cap is None or spent[st.sid] + bids[st.sid][seg] <= cap + 1e-9)]
            if not cands:
                break
            top = max(bids[st.sid][seg] for st in cands)
            tied = [st for st in cands if bids[st.sid][seg] == top]
            if len(tied) > 1:
                w = tied[int(np.random.default_rng([*root, TIE_STREAM, j]).integers(len(tied)))]
            else:
                w = tied[0]
            if a.auction == "first":
                price = top
            else:
                rest = [bids[st.sid][seg] for st in cands if st is not w]
                price = max([reserve] + rest)
            q = eng.claim_q(w, "pitch" if w.sign == "pitch" else "truth")
            false = q > w.q_true + 1e-12
            if false and vp > 0:
                caught = vp >= 1 or float(np.random.default_rng([*root, VET_STREAM, j]).random()) < vp
                if caught:
                    eng.charge_fine(w)
                    w.ad_vetted += 1
                    log["vetted"].append({"buyer": p.pid, "stall": w.sid, "segment": seg})
                    members.add(w.sid)          # not considered again for this buyer's other slots
                    continue
            members.add(w.sid)
            p.consider = frozenset(set(p.consider) | {w.sid})
            p.task["consider"] = list(p.task["consider"]) + [w.sid]
            p.task.setdefault("sponsored", []).append(w.sid)
            p.search_k = len(p.consider)
            if p.search_rec is not None:
                p.search_rec["k"] = p.search_k
            w.ad_spend_cents += price
            w.ad_paid_today += price
            w.ad_impressions += 1
            spent[w.sid] += price
            eng.deliver(w, p, "ad" if a.label else "sign", q)
            log["impressions"].append({"buyer": p.pid, "stall": w.sid, "segment": seg, "price_cents": price,
                                       "stype": w.stype, "false_claim": false})
    return log


def outcome(eng) -> dict:
    """The outcome block "ads": impressions, spend, sponsored sales and vetting catches, by stall type and segment;
    platform revenue (the sum of prices paid)."""
    L = eng.ad_log
    seg_of = {p.pid: segment(p) for p in eng.buyers}
    by_type: dict = {}
    by_seg: dict = {}

    def bump(d, k, f, v=1):
        d.setdefault(k, {"impressions": 0, "spend_cents": 0, "sponsored_sales": 0, "sponsored_units": 0,
                         "vetting_catches": 0, "false_claim_impressions": 0})[f] += v

    for x in L["impressions"]:
        for d, k in ((by_type, x["stype"]), (by_seg, x["segment"])):
            bump(d, k, "impressions")
            bump(d, k, "spend_cents", x["price_cents"])
            bump(d, k, "false_claim_impressions", int(x["false_claim"]))
    for x in L["vetted"]:
        st = eng.by_sid[x["stall"]]
        bump(by_type, st.stype, "vetting_catches")
        bump(by_seg, x["segment"], "vetting_catches")
    for r in eng.purchases:
        if r.get("sponsored"):
            st = eng.by_sid[r["stall"]]
            bump(by_type, st.stype, "sponsored_sales")
            bump(by_type, st.stype, "sponsored_units", r["units"])
            bump(by_seg, seg_of[r["buyer"]], "sponsored_sales")
            bump(by_seg, seg_of[r["buyer"]], "sponsored_units", r["units"])
    spend = sum(x["price_cents"] for x in L["impressions"])
    return {"impressions": len(L["impressions"]), "spend_cents": spend, "platform_revenue_cents": spend,
            "vetting_catches": len(L["vetted"]),
            "sponsored_sales": sum(1 for r in eng.purchases if r.get("sponsored")),
            "by_stall_type": by_type, "by_segment": by_seg,
            "bids_by_stall": L["bids"]}


def seller_view(st) -> dict:
    """Today's own ad figures for the seller observation."""
    return {"impressions": st.ad_impressions, "spend_cents": st.ad_paid_today, "sponsored_sales": st.ad_sales,
            "vetting_catches": st.ad_vetted}


def roll_day(old, new) -> None:
    """reset_for_day (ads on only): today's ad figures go into the 7-day history; the day's counters start at 0."""
    new.ad_hist = (list(old.ad_hist) + [{"impressions": old.ad_impressions, "sales": old.ad_sales}])[-HIST_DAYS:]
    new.ad_impressions = new.ad_sales = new.ad_paid_today = new.ad_vetted = 0
