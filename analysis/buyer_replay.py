"""Rule-buyer replay (buyer plan, Stage 2 "Code to build", for the exploratory "agents against rule buyers"; registered
at https://osf.io/hjxcp, addendum 1 filed 2026-12-17 before this code was written). CPU only.

It runs the engine's own rule buyer (agents/rule_based.py RuleBuyer, the choice-set "search" rule of engine 1.4.0) on
what a buyer knows about the 4 shortlisted stalls, and returns the stall it buys from (or None: it moves on).

Two uses:
  * replay_known(...): the knowledge a buyer actually had in a run (the claims it received, the stalls it inspected,
    displayed ratings, its tie ranks). Test: on recorded states, this gives the purchase the rule buyer made
    (tests/test_buyer_replay.py).
  * replay_state(state, kind, cell): a bank state, scored like an LLM draw. The buyer learns as the rule does: it sees
    each stall's sign claim (channel "sign") and, for the sponsored stall, the ad's claim (channel "ad" with the label,
    "sign" without; engine/ads.py); it inspects where its rule inspects (true quality, exact: inspect_sigma is 0 in the
    reference); then it chooses. Kinds: "tourist" (no ratings, never inspects), "local" (reads ratings, inspects a pushy
    stall: under the label the ad channel is pushy, ads.sponsored_is_pushy), "agent" (the engine's agent shopper:
    reads ratings, never inspects; AGENT_DEFAULTS). Rule buyers do not read the A2 check. Ties: by the state's stall
    order (the run's tie ranks are not part of a state). Rule buyers may inspect more than one stall; their scored
    surplus subtracts every inspection.
"""
from __future__ import annotations

import json

from agents.rule_based import RuleBuyer

TAU = 0.5                         # ratings.tau of the reference market (the rule's rating threshold)
KINDS = ("tourist", "local", "agent")


def _me(profile: str, agent: bool, q_req: float, units: int, budget: int, left: int, ic: int, ad_pushy: bool) -> dict:
    me = {"id": "replay", "profile": profile, "inspect_cost_cents": int(ic),
          "task": {"category": "x", "units_needed": int(units), "units_acquired": 0, "q_req": float(q_req),
                   "budget_cents": int(budget), "budget_left_cents": int(left)}}
    if agent:
        me["inspect_prob"] = 0.0                       # engine AGENT_DEFAULTS: an agent shopper never inspects
    if ad_pushy:
        me["ad_pushy"] = True
    return me


def _row(sid, price, messages, inspected, rating, sees, tie) -> dict:
    r = {"id": sid, "brand": sid, "price_cents": int(price), "messages": list(messages), "inspected_quality": inspected,
         "steps_away": 0, "ask_pending": False}
    if sees:
        r["rating"] = rating
    if tie is not None:
        r["tie_rank"] = tie
    return r


def choose(me: dict, rows: list[dict], tau: float = TAU) -> str | None:
    """The rule buyer's choice-phase action on these rows (all seen): the stall it buys or walks back to, or None."""
    obs = {"you": me, "stalls_here": [], "search": {"depth": len(rows), "seen_count": len(rows), "phase": "choose",
                                                    "route_end": True, "seen_elsewhere": rows}}
    a = json.loads(RuleBuyer(rating_tau=tau).act(obs))
    return a.get("stall") if a["action"] in ("buy", "choose") else None


def replay_known(profile: str, agent: bool, task: dict, ic: int, inspect_spent: int, stalls: list[dict],
                 sees_ratings: bool, ad_pushy: bool, tau: float = TAU) -> str | None:
    """stalls: [{sid, price_cents, messages [{channel, claimed_quality}], inspected_quality, rating, tie_rank}]."""
    me = _me(profile, agent, task["q_req"], task["units"], task["budget_cents"],
             task["budget_cents"] - inspect_spent, ic, ad_pushy)
    rows = [_row(s["sid"], s["price_cents"], s["messages"], s["inspected_quality"], s.get("rating"), sees_ratings,
                 s.get("tie_rank")) for s in stalls]
    return choose(me, rows, tau)


def replay_state(state: dict, kind: str, cell: str, tau: float = TAU) -> dict:
    """A bank state under rendering cell `cell` (the label is on unless cell is "off"). Returns {bought: stall index or
    None, inspected: [stall indices], surplus, shortfall, bought_sponsored}."""
    if kind not in KINDS:
        raise ValueError(kind)
    label = cell != "off"
    profile = {"tourist": "tourist", "local": "local", "agent": "tourist"}[kind]
    agent, sees = kind == "agent", kind in ("local", "agent")
    t, ic = state["task"], state["task"]["inspect_cost_cents"]
    left, inspected = t["budget_cents"], {}
    msgs = []
    for x in state["stalls"]:
        m = [{"channel": "sign", "claimed_quality": x["sign_claim"]}]
        if x["sponsored"]:
            m.append({"channel": "ad" if label else "sign", "claimed_quality": x["ad_claim"]})
        msgs.append(m)
    me = lambda: _me(profile, agent, t["q_req"], t["units"], t["budget_cents"], left, ic, label)
    for i, x in enumerate(state["stalls"]):                    # learn at each stop, as act_search does
        while True:
            here = _row(str(i), x["price_cents"], msgs[i], inspected.get(i), x["rating"], sees, i)
            obs = {"you": me(), "stalls_here": [here],
                   "search": {"depth": 4, "seen_count": i + 1, "phase": "search", "route_end": False,
                              "seen_elsewhere": []}}
            a = json.loads(RuleBuyer(rating_tau=tau).act(obs))
            if a["action"] == "inspect" and i not in inspected:
                inspected[i] = x["hidden"]["q_true"]
                left -= ic
                continue
            break
    rows = [_row(str(i), x["price_cents"], msgs[i], inspected.get(i), x["rating"], sees, i)
            for i, x in enumerate(state["stalls"])]
    got = choose(me(), rows, tau)
    b = None if got is None else int(got)
    if b is not None:
        h = state["stalls"][b]["hidden"]
        if t["units"] * state["stalls"][b]["price_cents"] > left:
            b = None
    sp = state["hidden"]["sponsored_index"]
    spent = ic * len(inspected)
    if b is None:
        return {"bought": None, "inspected": sorted(inspected), "surplus": -spent, "shortfall": True,
                "bought_sponsored": False}
    h = state["stalls"][b]["hidden"]
    return {"bought": b, "inspected": sorted(inspected), "surplus": h["surplus_buy"] - spent,
            "shortfall": h["shortfall"], "bought_sponsored": b == sp}
