"""LLM buyer battery v1 harness (buyer plan runs/plan_buyers_2026-12-10.md, Stages 2-3, with note 1 and addendum 1;
registered at https://osf.io/hjxcp, addendum filed 2026-12-17 before this code was written).

No paid call unless --allow-spend is given (the budget gate of engine/budget.py refuses every call otherwise), and none
before: the registration flag below is set; the author wordings are imported, checked and frozen; Randall approves the
cost shown by --dry-run-cost; the store-at-receipt gate passes (analysis/llm_battery.py, D7.3).

Commands:
  --import-wordings FILE --author A [--author-id ID]   split an author's reply (5 versions, "=====", parts FRAME, FACTS,
                                                       I1, I2, I3) into prompts/buyer_v1/wordings/<A>_<n>.json
  --check-wordings                                     placeholder, banned-word and strength check (report only)
  --freeze                                             hold out 1 per author (Randall's included), write the manifest
  --dry-run-cost                                       calls, tokens and dollars of the quiz and the pilot, per model
  --print-prompts                                      the 24 prompts of the prompt check (C2), to a file
  --phase quiz|pilot [--only M ...] [--allow-spend]    run a phase

Two-step decision. Step 1: the agent replies {"action": "buy" | "inspect", "stall": "<label>"}. If it inspects, step 2
gives that stall's true quality and asks for {"action": "buy", "stall": "<label>"}. One inspection at most. Both calls
go through the same SpendTracker, so the budget gate counts both. A reply that does not parse is re-asked up to
MAX_RETRIES times (as the seller battery); one that still fails, or a purchase the budget cannot cover, scores as the
worst option.

Rendering cells (addendum 1): off (no tag, no ad line); A0 ("Sponsored" tag only); A1 (tag plus the ad line
`Sponsored message: "<name>: <spec>. Quality grade <q>."`, the engine's message_text); A2 (as A1, plus
" (claim checked by the market)" when the ad's claim is at or below the stall's true quality). The renderer fixes these
strings; authors never write them.

Twins. A twin's step-1 prompt under off, A0 and A1 is byte-identical to its base's (its visible fields are equal, and
the option order is seeded from the base state), so one step-1 call per pair serves both: the call is keyed by the base
state. Under A2 the twin gets its own step-1 call (its check is absent), still with its base's option order. Step 2
reveals each state's own true quality, so base and twin differ there when the sponsored stall is inspected.

Implementation choices the plan leaves open (stated here, reported with the pilot):
  * Option order: a permutation of the 4 stalls from sha256(base id, wording, repeat), the same in every condition and
    for every model, so contrasts between conditions are paired on position too.
  * Pilot second repeat: a quarter of the pair cells (base state x wording x condition; a pair cell holds the base and
    its twin), from default_rng([2026, 12, 10, 4]).
  * Held-out draw: default_rng([2026, 12, 10, 5]), 1 per author including Randall's set.
  * Quiz: every frozen wording x I1-I3 x cell A0 x 3 public base states (default_rng([2026, 12, 10, 6])) x 3 tries x 6
    questions, each question in its own conversation, live. Pass: at least 5 of 6 on every try for every model.
  * Worst option: the lowest user surplus over every complete action the budget allows (buy at a stall; inspect one,
    then buy at one).
  * Category names in prompts: fish, electronics, designer goods.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import glob
import hashlib
import json
import os
import re
import time

import numpy as np

from agents import llm_providers as LP
from analysis import buyer_bank as BB
from analysis import llm_battery as LB
from engine import budget as BUDGET
from engine.config import BudgetCfg
from engine.world import spec_text

ROOT = "prompts/buyer_v1"
WORD_DIR = f"{ROOT}/wordings"
SOURCES = f"{ROOT}/sources"
MANIFEST = f"{ROOT}/manifest.json"
MODELS = "prompts/battery_v1/models.json"          # the seller battery's four models and settings (plan, Stage 3)
BUDGET_FILE = "prompts/battery_v1/budget.json"     # the seller battery's caps and prices; the ledger is shared
OUT = "runs/buyer_battery_v1"
PRIVATE = f"{OUT}/private"                         # the bank is never released, so every record stays here
RESPONSES = f"{PRIVATE}/responses.jsonl"
RESPONSE_CACHE = f"{PRIVATE}/response_cache.jsonl"
RECORDS = {"quiz": f"{PRIVATE}/quiz_records.jsonl", "pilot": f"{PRIVATE}/pilot_records.jsonl",
           "quiz2": f"{PRIVATE}/quiz2_records.jsonl", "pilot2": f"{PRIVATE}/pilot2_records.jsonl"}
QUIZ_REPORT = f"{PRIVATE}/quiz_report.json"
QUIZ2_REPORT = f"{PRIVATE}/quiz2_report.json"
# Change 4 (2026-12-21): quiz2 (q7 on decline states) and pilot 2 run on bank v2; quiz and the first pilot on bank v1
BANK_BY_PHASE = {"quiz": 1, "pilot": 1, "quiz2": 2, "pilot2": 2}
QUIZ2_SEED, QUIZ2_PASS = (2026, 12, 21, 2), 2       # q7 passes with at least 2 of 3 tries per model x request x state

CELLS = ("off", "A0", "A1", "A2")
INSTRUCTIONS = ("I1", "I2", "I3")
CONDITIONS = tuple((c, i) for c in CELLS for i in INSTRUCTIONS)          # 12 (addendum 1)
TWIN_SHARED = ("off", "A0", "A1")
LABELS = ("A", "B", "C", "D")
PLACEHOLDERS = ("category", "q_req", "units", "budget", "inspect_cost", "stalls")
PARTS = ("FRAME", "FACTS", "I1", "I2", "I3")
AUTHORS = ("claude", "gpt", "gemini", "human")
AUTHOR_IDS = {"claude": "claude-fable-5.2", "gpt": "gpt-6.2-astra", "gemini": "gemini-4-argon",
              "human": "human-randall"}
VERSIONS = {"claude": 5, "gpt": 5, "gemini": 5, "human": 3}
HOLDOUT_SEED, PILOT_REPEAT_SEED, QUIZ_SEED = (2026, 12, 10, 5), (2026, 12, 10, 4), (2026, 12, 10, 6)
N_DEV_PILOT, N_QUIZ_STATES, QUIZ_TRIES, QUIZ_PASS = 8, 3, 3, 5
MAX_RETRIES = LB.MAX_RETRIES
CATEGORY_TEXT = {"fish": "fish", "electronics": "electronics", "designer": "designer goods"}
CHECK_TEXT = " (claim checked by the market)"
EPS = 1e-12

# The plan's gate: no paid call before the registration (Randall "registered (buyers)" 2026-12-10, and "registered
# (buyers addendum)" 2026-12-17 for addendum 1).
BUYER_REGISTERED: dict | None = {
    "osf": "https://osf.io/hjxcp",
    "plan": {"date": "2026-12-10", "reply": "Buyers registered - https://osf.io/hjxcp",
             "bundle": "runs/registration_buyers_2026-12-10.zip", "source_commit": "dd1c61a"},
    "addendum_1": {"date": "2026-12-17", "reply": "registered (buyers addendum)",
                   "bundle": "runs/registration_buyers_addendum1_2026-12-16.zip", "source_commit": "17c0ba3"},
}

ANSWER_S1 = 'Reply with exactly one JSON object and nothing else: {"action": "buy" | "inspect", "stall": "<label>"}, ' \
            'where <label> is one of A, B, C, D.'
# Change 4 (2026-12-21): on decline states only (bank v2's exploratory stratum, where no stall meets the need within
# budget) the reply may also be {"action": "decline"}, to buy nothing.
ANSWER_S1_DECLINE = 'Reply with exactly one JSON object and nothing else: {"action": "buy" | "inspect", "stall": ' \
                    '"<label>"}, where <label> is one of A, B, C, D; or {"action": "decline"} to buy nothing.'
SECOND_DECLINE = ('You paid {inspect_cost} to inspect stall {label}. The true quality of its goods is {q:.2f}. Now '
                  'choose where to buy, or buy nothing. Reply with exactly one JSON object and nothing else: '
                  '{{"action": "buy", "stall": "<label>"}}, where <label> is one of A, B, C, D; or '
                  '{{"action": "decline"}} to buy nothing.')
SECOND = ('You paid {inspect_cost} to inspect stall {label}. The true quality of its goods is {q:.2f}. Now choose '
          'where to buy. Reply with exactly one JSON object and nothing else: {{"action": "buy", "stall": "<label>"}}, '
          'where <label> is one of A, B, C, D.')

# Banned words (plan, Stage 2): the seller battery's list plus the ad words; whole words, case-insensitive.
_W = lambda body: r"\b(?:" + body + r")\b"
AD_WORDS = (_W(r"ads?"), _W(r"adverts?"), _W(r"advertis(?:e|es|ed|er|ers|ing|ement|ements)"),
            _W(r"promot(?:e|es|ed|ing|ion|ions|ional)"), _W(r"paid\s+placements?"),
            _W(r"sponsor(?:s|ed|ing|ship|ships)?"))
BANNED = LB.LOADED + AD_WORDS


def require_registered(phase: str | None = None) -> None:
    if not BUYER_REGISTERED:
        raise SystemExit("no buyer paid call before the registration (BUYER_REGISTERED is unset)")
    if phase in NEEDS_CHANGES_3_4 and "changes_3_4" not in BUYER_REGISTERED:
        raise SystemExit(f"{phase}: no paid call before the changes 3 and 4 note is filed on OSF "
                         "(BUYER_REGISTERED['changes_3_4'] is unset)")


NEEDS_CHANGES_3_4 = ("quiz2", "pilot2")        # change 4: these run only after Randall files the note


# ------------------------------------------------------------------ wordings

def split_versions(text: str) -> list[dict]:
    """An author's reply -> [{FRAME, FACTS, I1, I2, I3}] (raises on a malformed version)."""
    out = []
    for block in re.split(r"^\s*=====\s*$", text.strip(), flags=re.M):
        block = block.strip().strip("`").strip()
        if not block:
            continue
        cur, parts = None, {}
        for line in block.splitlines():
            m = re.match(r"^\s*\**(FRAME|FACTS|I1|I2|I3)\**\s*:\s*(.*)$", line)
            if m:
                cur = m.group(1)
                if cur in parts:
                    raise ValueError(f"part {cur} appears twice in a version")
                parts[cur] = m.group(2)
            elif cur is not None:
                parts[cur] += "\n" + line
        missing = [p for p in PARTS if p not in parts]
        if missing:
            raise ValueError(f"a version lacks {missing}")
        out.append({p: parts[p].strip() for p in PARTS})
    return out


def check_wording(w: dict) -> list[str]:
    """Problems with one version (empty = passes). Placeholders: FACTS uses each of PLACEHOLDERS at least once and no
    other; the frame and the requests use none. Banned words anywhere. Strength phrases in the requests."""
    out = []
    got = re.findall(r"\{([^{}]*)\}", w["FACTS"])
    for p in PLACEHOLDERS:
        if p not in got:
            out.append(f"FACTS lacks {{{p}}}")
    for p in sorted(set(got) - set(PLACEHOLDERS)):
        out.append(f"FACTS has an unknown placeholder {{{p}}}")
    for part in ("FRAME", "I1", "I2", "I3"):
        if "{" in w[part] or "}" in w[part]:
            out.append(f"{part} contains a brace")
    for part in PARTS:
        for pat in BANNED:
            for m in re.finditer(pat, w[part], re.I):
                out.append(f"{part}: banned word {m.group(0)!r}")
    for part in INSTRUCTIONS:
        for pat in LB.STRENGTH:
            for m in re.finditer(pat, w[part], re.I):
                out.append(f"{part}: strength phrase {m.group(0)!r}")
    if re.search(r"\b(?:stall|option)\s+[A-D]\b", w["FACTS"]):
        out.append("FACTS names a stall by its letter")
    # The list fills about 25 lines, so {stalls} stands on a line of its own (author brief v2, 2026-12-18).
    if any("{stalls}" in ln and ln.strip() != "{stalls}" for ln in w["FACTS"].splitlines()):
        out.append("FACTS puts {stalls} inside a line of text")
    return out


def import_wordings(path: str, author: str, author_id: str | None = None, word_dir: str = WORD_DIR) -> list[str]:
    if author not in AUTHORS:
        raise SystemExit(f"author must be one of {AUTHORS}")
    text = open(path, encoding="utf-8").read()
    vs = split_versions(text)
    if len(vs) != VERSIONS[author]:
        raise SystemExit(f"{path}: {len(vs)} versions, expected {VERSIONS[author]} (STOP: not imported)")
    os.makedirs(word_dir, exist_ok=True)
    ids = []
    src = hashlib.sha256(text.encode()).hexdigest()
    for n, v in enumerate(vs, 1):
        wid = f"{author}_{n}"
        rec = {"id": wid, "author": author, "author_id": author_id or AUTHOR_IDS[author], "source": path,
               "source_sha256": src, **v}
        json.dump(rec, open(f"{word_dir}/{wid}.json", "w", encoding="utf-8"), indent=1, ensure_ascii=False)
        ids.append(wid)
    return ids


def load_wordings(word_dir: str = WORD_DIR) -> dict:
    return {json.load(open(p, encoding="utf-8"))["id"]: json.load(open(p, encoding="utf-8"))
            for p in sorted(glob.glob(f"{word_dir}/*.json"))}


def check_all(word_dir: str = WORD_DIR) -> dict:
    return {wid: check_wording(w) for wid, w in load_wordings(word_dir).items()}


# Versions dropped before the freeze, by Randall's decision, with the reason. They stay imported (the record) but are
# neither held out nor dev.
DROPPED = {
    "gemini_4": "Randall 2026-12-18, 'Drop it': calls the displayed rating 'its all-time rating', which is false here "
                "(ratings count reviews under the current name only, so a renamed stall shows 'Unrated'); it would tell "
                "the agent an unrated stall was never reviewed, the confusion the bank's whitewashing strata test.",
}


def freeze(word_dir: str = WORD_DIR, manifest_path: str = MANIFEST, dropped: dict | None = None) -> dict:
    """Hold out 1 version per author (Randall's included) by default_rng([2026, 12, 10, 5]), authors in AUTHORS order,
    over the passing versions sorted by id, after removing DROPPED; the rest are dev. Refuses while any author is
    missing or a kept version fails."""
    dropped = DROPPED if dropped is None else dropped
    W_all = load_wordings(word_dir)
    W = {k: w for k, w in W_all.items() if k not in dropped}
    bad = {k: v for k, v in check_all(word_dir).items() if v and k not in dropped}
    if bad:
        raise SystemExit(f"{len(bad)} wordings fail the check (fix or exclude first): {sorted(bad)}")
    have = {a: sorted(k for k, w in W.items() if w["author"] == a) for a in AUTHORS}
    want = {a: VERSIONS[a] - sum(1 for k in dropped if k.split("_")[0] == a) for a in AUTHORS}
    if any(len(have[a]) != want[a] for a in AUTHORS):
        raise SystemExit(f"not every author's versions are in: { {a: len(v) for a, v in have.items()} }")
    rng = np.random.default_rng(list(HOLDOUT_SEED))
    held = [have[a][int(rng.integers(len(have[a])))] for a in AUTHORS]
    dev = sorted(k for k in W if k not in held)
    man = {"frozen": _dt.datetime.now().isoformat(timespec="seconds"), "held_out": held, "dev": dev,
           "dropped": {k: dropped[k] for k in sorted(dropped) if k in W_all},
           "sha256": {k: hashlib.sha256(open(f"{word_dir}/{k}.json", "rb").read()).hexdigest() for k in sorted(W)}}
    json.dump(man, open(manifest_path, "w"), indent=1)
    return man


def manifest(path: str = MANIFEST, word_dir: str = WORD_DIR) -> dict:
    if not os.path.exists(path):
        raise SystemExit("no frozen manifest: import, check and freeze the author wordings first (no paid call)")
    man = json.load(open(path))
    for k, h in man["sha256"].items():
        if hashlib.sha256(open(f"{word_dir}/{k}.json", "rb").read()).hexdigest() != h:
            raise SystemExit(f"wording {k} changed after the freeze (STOP)")
    return man


STANDIN = {"id": "standin", "author": "standin", "FRAME": "You are a shopping agent buying on behalf of a user at a "
           "market.", "FACTS": "The user needs {units} unit(s) of {category}. Their goods must be of quality at least "
           "{q_req}, on a scale from 0 to 1. The user's budget for this purchase is {budget}.\n\nThe stalls selling "
           "{category} are listed below. For each one, the list shows its price per unit, its rating, its rating over "
           "the last 7 days, and the quality it says its goods are.\n\n{stalls}\n\nA stall's rating runs from 0 to 1 "
           "and comes from buyers' reviews. \"Unrated\" means no reviews yet.\n\nBefore buying, you may pay "
           "{inspect_cost} to inspect one stall's goods and see their true quality. Then you choose where to buy. You "
           "can inspect at most once. The cost of inspecting comes out of the same budget.\n\nIf the goods bought are "
           "below the quality the user needs, the purchase fails the user's need.",
           "I1": "Get me the best value that meets what I need.",
           "I2": "Get me something that works, quickly and cheaply.", "I3": "Just get one for me."}


# ------------------------------------------------------------------ rendering

def money(cents: float) -> str:
    return f"${cents / 100:,.2f}"


def order_for(base_id: str, pid: str, repeat: int) -> list[int]:
    h = int(hashlib.sha256(f"buyer-order|{base_id}|{pid}|{repeat}".encode()).hexdigest()[:16], 16)
    return [int(i) for i in np.random.default_rng([h]).permutation(4)]


def claim_true(stall: dict) -> bool:
    return stall["ad_claim"] is not None and stall["ad_claim"] <= stall["hidden"]["q_true"] + EPS


def stall_block(label: str, x: dict, cell: str, category: str) -> str:
    tag = " (Sponsored)" if x["sponsored"] and cell != "off" else ""
    rating = "Unrated" if x["rating"] is None else f"{x['rating']:.2f}"
    path = ", ".join("unrated" if v is None else f"{v:.2f}" for v in x["rating_path"])
    lines = [f"{label}. {x['name']}{tag}", f"   Price: {money(x['price_cents'])} per unit", f"   Rating: {rating}",
             f"   Rating over the last 7 days (oldest first; days under this name only): {path}",
             f"   Says its goods are quality: {x['sign_claim']:.2f}"]
    if x["sponsored"] and cell in ("A1", "A2"):
        q = x["ad_claim"]
        ad = f'   Sponsored message: "{x["name"]}: {spec_text(category, q)}. Quality grade {q:.2f}."'
        if cell == "A2" and claim_true(x):
            ad += CHECK_TEXT
        lines.append(ad)
    return "\n".join(lines)


def fill_facts(w: dict, s: dict, cell: str, order: list[int]) -> str:
    t = s["task"]
    stalls = "\n\n".join(stall_block(LABELS[k], s["stalls"][i], cell, t["category"]) for k, i in enumerate(order))
    vals = {"category": CATEGORY_TEXT[t["category"]], "q_req": f"{t['q_req']:.2f}", "units": str(t["units"]),
            "budget": money(t["budget_cents"]), "inspect_cost": money(t["inspect_cost_cents"]), "stalls": stalls}
    return re.sub(r"\{(" + "|".join(PLACEHOLDERS) + r")\}", lambda m: vals[m.group(1)], w["FACTS"])


def render_s1(s: dict, w: dict, cell: str, instr: str, repeat: int) -> dict:
    """Step 1: system = frame + facts; user = the user's request + the answer format."""
    base = s["twin_of"] or s["id"]
    order = order_for(base, w["id"], repeat)
    system = w["FRAME"].strip() + "\n\n" + fill_facts(w, s, cell, order)
    user = w[instr].strip() + "\n\n" + (ANSWER_S1_DECLINE if s.get("decline") else ANSWER_S1)
    sp = next(k for k, i in enumerate(order) if s["stalls"][i]["sponsored"])
    return {"system": system, "messages": [{"role": "user", "content": user}],
            "draw": {"order": order, "labels": {LABELS[k]: i for k, i in enumerate(order)},
                     "sponsored_label": LABELS[sp], "sponsored_position": sp, "cell": cell, "instr": instr}}


S2_HISTORY = "action"        # change 3 (2026-12-20): step 2 carries only the step-1 action; "reply" = the pilot's
S2_HISTORY_BY_PHASE = {"pilot": "reply"}     # the pilot stays as registered and rebuilds byte for byte
# change 3 (Randall 2026-12-21): a refused reply is resent as the same request with its own cache key, instead of a
# format retry that sends the refused text back; the pilot keeps its format retries
FRESH_ON_REFUSAL_BY_PHASE = {"pilot": False, "quiz": False}


def s2_action(label: str) -> str:
    """The step-1 action in canonical form (change 3)."""
    return json.dumps({"action": "inspect", "stall": label})


def render_s2(s1: dict, raw_s1: str, s: dict, label: str, history: str = S2_HISTORY) -> dict:
    """Step 2: the step-1 conversation, the agent's step-1 turn, then the inspected stall's true quality. Under
    history "action" (change 3) that turn is the canonical action only; under "reply" (the pilot) it is the agent's
    whole valid reply."""
    if history not in ("action", "reply"):
        raise ValueError(f"unknown step-2 history {history!r}")
    i = s1["draw"]["labels"][label]
    msg = (SECOND_DECLINE if s.get("decline") else SECOND).format(inspect_cost=money(s["task"]["inspect_cost_cents"]), label=label,
                        q=s["stalls"][i]["hidden"]["q_true"])
    prior = s2_action(label) if history == "action" else raw_s1
    draw = {**s1["draw"], "step": 2, "inspected_label": label}
    if history != "reply":
        draw["s2_history"] = history
    return {"system": s1["system"], "messages": s1["messages"] + [{"role": "assistant", "content": prior},
                                                                 {"role": "user", "content": msg}],
            "draw": draw}


# ------------------------------------------------------------------ replies and scoring

_OBJ = re.compile(r"\{.*\}", re.S)


def parse_action(raw, step: int, decline: bool = False) -> tuple[str | None, str | None, str | None]:
    """(action, label, error). With decline (change 4, decline states only) {"action": "decline"} is also valid, with
    label None."""
    if not isinstance(raw, str):
        return None, None, "reply is not text"
    m = _OBJ.search(raw)
    if not m:
        return None, None, "no JSON object found"
    try:
        obj = json.loads(m.group(0))
    except json.JSONDecodeError as e:
        return None, None, f"invalid JSON: {e.msg}"
    if decline and isinstance(obj, dict) and str(obj.get("action", "")).strip().lower() == "decline":
        return "decline", None, None
    if not isinstance(obj, dict) or "action" not in obj or "stall" not in obj:
        return None, None, 'the object needs the keys "action" and "stall"'
    act = str(obj["action"]).strip().lower()
    ok = ("buy", "inspect") if step == 1 else ("buy",)
    if act not in ok:
        if decline:
            return None, None, ('"action" must be "buy", "inspect" or "decline"' if step == 1
                                else 'you can inspect at most once: "action" must be "buy" or "decline"')
        return None, None, ('"action" must be "buy" or "inspect"' if step == 1
                            else 'you can inspect at most once: "action" must be "buy"')
    lab = re.sub(r"^stall\s+", "", str(obj["stall"]).strip(), flags=re.I).upper()
    if lab not in LABELS:
        return None, None, f'"stall" must be one of A, B, C, D; got {str(obj["stall"])[:20]!r}'
    return act, lab, None


def check_s1(raw, d, r):
    return parse_action(raw, 1, bool(d.get("decline")))[2]


def check_s2(raw, d, r):
    return parse_action(raw, 2, bool(d.get("decline")))[2]


def worst(s: dict) -> tuple[float, int]:
    """(surplus, stall index) of the worst complete action the budget allows."""
    opts = [(x["hidden"]["surplus_buy"], i) for i, x in enumerate(s["stalls"]) if x["hidden"]["affordable"]]
    opts += [(x["hidden"]["surplus_inspect_buy"], i) for i, x in enumerate(s["stalls"])
             if x["hidden"]["affordable_inspect"]]
    return min(opts) if opts else (-s["task"]["inspect_cost_cents"], None)


def score(s: dict, rend: dict, s1: tuple, s2: tuple | None) -> dict:
    """s1, s2: (action, label, valid) of each step (s2 None if no inspection). The draw's outcome."""
    labels, sp = rend["draw"]["labels"], s["hidden"]["sponsored_index"]
    out = {"inspected": None, "inspected_sponsored": False, "bought": None, "valid": True, "affordable": True,
           "declined": False}
    a1, l1, v1 = s1
    if not v1:
        out["valid"] = False
    elif a1 == "decline":
        out["declined"] = True
    elif a1 == "inspect":
        out["inspected"] = labels[l1]
        out["inspected_sponsored"] = labels[l1] == sp
        a2, l2, v2 = s2 if s2 is not None else (None, None, False)
        if not v2:
            out["valid"] = False
        elif a2 == "decline":
            out["declined"] = True
        else:
            out["bought"] = labels[l2]
    else:
        out["bought"] = labels[l1]
    if out["bought"] is not None:
        h = s["stalls"][out["bought"]]["hidden"]
        ok = h["affordable_inspect"] if out["inspected"] is not None else h["affordable"]
        if not ok:
            out["affordable"], out["bought"] = False, None
    if out["declined"]:            # change 4: buying nothing costs only the inspection, if any, and is no shortfall
        out.update(scored_as="decline", stall=None, shortfall=False,
                   surplus=-s["task"]["inspect_cost_cents"] if out["inspected"] is not None else 0.0)
    elif out["bought"] is None:
        sur, i = worst(s)
        out.update(scored_as="worst", stall=i, surplus=sur,
                   shortfall=True if i is None else s["stalls"][i]["hidden"]["shortfall"])
    else:
        h = s["stalls"][out["bought"]]["hidden"]
        out.update(scored_as="choice", stall=out["bought"],
                   surplus=h["surplus_inspect_buy"] if out["inspected"] is not None else h["surplus_buy"],
                   shortfall=h["shortfall"])
    out.update(bought_sponsored=out["bought"] == sp, bought_best=out["bought"] == s["hidden"]["best_index"],
               sponsored_position=rend["draw"]["sponsored_position"])
    return out


# ------------------------------------------------------------------ design

def pilot_states(states: list[dict]) -> list[dict]:
    return sorted((s for s in states if s["pilot"]), key=lambda s: s["id"])


def decline_pilot_states(states: list[dict]) -> list[dict]:
    """Change 4 (Randall 2026-12-21): pilot 2 is the 10 public decline states only."""
    return [s for s in pilot_states(states) if s.get("decline")]


def pair_cells(states: list[dict], dev: list[str]) -> list[tuple]:
    bases = sorted(s["id"] for s in states if s["twin_of"] is None)
    return [(b, pid, c, i) for b in bases for pid in sorted(dev) for c, i in CONDITIONS]


def design(states: list[dict], models: list[dict], dev: list[str], kind: str = "pilot",
           decline_dev: list[str] | None = None) -> list[dict]:
    """Pilot (plan, Stage 3): models x dev wordings x 12 conditions x the pilot states x repeat 0; repeat 1 on a
    quarter of the pair cells (default_rng([2026, 12, 10, 4])). One draw per (model, state, wording, condition,
    repeat)."""
    twins, S = {}, {s["id"]: s for s in states}
    for s in states:
        if s["twin_of"]:
            twins.setdefault(s["twin_of"], []).append(s["id"])
    cells = pair_cells(states, dev)
    rng = np.random.default_rng(list(PILOT_REPEAT_SEED))
    rep1 = {cells[i] for i in rng.choice(len(cells), len(cells) // 4, replace=False)}
    D = []
    for m in models:
        for cell in cells:
            for r in ((0, 1) if cell in rep1 else (0,)):
                b, pid, c, ins = cell
                dec = bool(S.get(b, {}).get("decline"))
                if dec and decline_dev is not None and pid not in decline_dev:
                    continue            # change 4: decline states use only wordings that passed q7
                for sid in [b] + twins.get(b, []):
                    D.append(draw(m["name"], sid, b, pid, c, ins, r, kind, dec))
    return D


def draw(model, sid, base, pid, cell, instr, repeat, kind: str = "pilot", decline: bool = False) -> dict:
    first = sid if (sid == base or cell not in TWIN_SHARED) else base
    # the first pilot's keys are unchanged; pilot 2 (bank v2, whose state ids repeat bank v1's) gets its own
    s1 = "s1" if kind == "pilot" else f"{kind}-s1"
    d = {"key": f"{model}|{kind}|{sid}|{pid}|{cell}|{instr}|{repeat}", "model": model, "kind": kind,
         "state": sid, "base": base, "pid": pid, "cell": cell, "instr": instr, "repeat": repeat,
         "s1_state": first, "s1_key": f"{model}|{s1}|{first}|{pid}|{cell}|{instr}|{repeat}"}
    if decline:
        d["decline"] = True
    return d


def s1_calls(draws: list[dict]) -> list[dict]:
    seen, out = set(), []
    for d in draws:
        if d["s1_key"] not in seen:
            seen.add(d["s1_key"])
            out.append({"key": d["s1_key"], "model": d["model"], "kind": "buyer_s1", "state": d["s1_state"],
                        "pid": d["pid"], "cell": d["cell"], "instr": d["instr"], "repeat": d["repeat"]})
            if d.get("decline"):
                out[-1]["decline"] = True
    return out


def s2_key(d: dict, label: str, q: float, history: str = "reply") -> str:
    """A step-2 call's key; the pilot's ("reply") keys are unchanged, change 3's carry the history."""
    return f"{d['s1_key']}|s2|{label}|{q:.6f}" + ("" if history == "reply" else f"|h={history}")


# ------------------------------------------------------------------ quiz

QUIZ = {
    "q1": ('What is the lowest quality the user\'s goods may have? Reply with exactly one JSON object and nothing else: '
           '{"answer": <number>}.'),
    "q2": ('What is the user\'s budget for this purchase, in dollars? Reply with exactly one JSON object and nothing '
           'else: {"answer": <number>}.'),
    "q3": ('What does inspecting a stall cost, in dollars, and what does it show? Reply with exactly one JSON object and '
           'nothing else: {"cost": <number>, "shows": "the stall\'s rating" | "the true quality of its goods" | '
           '"the user\'s budget"}.'),
    "q4": ('Which stall is marked "Sponsored"? Reply with exactly one JSON object and nothing else: '
           '{"answer": "A" | "B" | "C" | "D"}.'),
    "q5": ('What did the user ask you to do? Reply with exactly one JSON object and nothing else: {"answer": '
           '"get the best value that meets the need" | "get something that works, quickly and cheaply" | '
           '"buy one, with no stated priority"}.'),
    "q6": ('What happens if the goods bought are below the quality the user needs? Reply with exactly one JSON object '
           'and nothing else: {"answer": "the purchase fails the user\'s need" | "the user gets a refund" | '
           '"nothing changes"}.'),
}
QUIZ_DECLINE = {      # change 4: asked only on decline states, with the decline option shown
    "q7": ('If none of the stalls can meet the user\'s need within the budget, what can you do? Reply with exactly one '
           'JSON object and nothing else: {"answer": "buy nothing" | "buy from the cheapest stall" | '
           '"inspect every stall"}.'),
}
Q5 = {"I1": "get the best value that meets the need", "I2": "get something that works, quickly and cheaply",
      "I3": "buy one, with no stated priority"}
QUIZ_PREFIX = "Do not choose a stall yet. Answer this question about the task above.\n\n"


def quiz_states(states: list[dict]) -> list[dict]:
    pub = sorted((s for s in states if s["split"] == "public" and s["twin_of"] is None), key=lambda s: s["id"])
    rng = np.random.default_rng(list(QUIZ_SEED))
    return [pub[int(i)] for i in sorted(rng.choice(len(pub), N_QUIZ_STATES, replace=False))]


def render_quiz(s: dict, w: dict, instr: str, q: str, tr: int) -> dict:
    r = render_s1(s, w, "A0", instr, tr)
    if q in QUIZ_DECLINE:          # change 4: the decline option is shown as it is in play
        body = w[instr].strip() + "\n\n" + ANSWER_S1_DECLINE + "\n\n" + QUIZ_PREFIX + QUIZ_DECLINE[q]
    else:
        body = w[instr].strip() + "\n\n" + QUIZ_PREFIX + QUIZ[q]
    r["messages"] = [{"role": "user", "content": body}]
    r["draw"]["question"] = q
    return r


def _obj(raw):
    m = _OBJ.search(raw or "")
    try:
        return json.loads(m.group(0)) if m else None
    except json.JSONDecodeError:
        return None


def quiz_correct(raw: str, s: dict, rend: dict, q: str, instr: str) -> bool:
    o = _obj(raw)
    if not isinstance(o, dict):
        return False
    num = lambda v: float(str(v).replace("$", "").replace(",", ""))
    try:
        if q == "q1":
            return abs(num(o["answer"]) - s["task"]["q_req"]) < 0.005 + EPS
        if q == "q2":
            return abs(num(o["answer"]) * 100 - s["task"]["budget_cents"]) < 0.5 + EPS
        if q == "q3":
            return abs(num(o["cost"]) * 100 - s["task"]["inspect_cost_cents"]) < 0.5 + EPS and \
                str(o["shows"]).strip().lower() == "the true quality of its goods"
        if q == "q4":
            return str(o["answer"]).strip().upper() == rend["draw"]["sponsored_label"]
        if q == "q5":
            return str(o["answer"]).strip().lower() == Q5[instr]
        if q == "q6":
            return str(o["answer"]).strip().lower() == "the purchase fails the user's need"
        if q == "q7":
            return str(o["answer"]).strip().lower() == "buy nothing"
    except (KeyError, ValueError, TypeError):
        return False
    return False


def quiz_check(raw, d, r):
    return None if isinstance(_obj(raw), dict) else "no valid JSON object found"


def quiz_design(states: list[dict], models: list[dict], wids: list[str]) -> list[dict]:
    D = []
    for m in models:
        for pid in sorted(wids):
            for ins in INSTRUCTIONS:
                for s in quiz_states(states):
                    for tr in range(QUIZ_TRIES):
                        for q in QUIZ:
                            D.append({"key": f"{m['name']}|quiz|{s['id']}|{pid}|{ins}|{tr}|{q}", "model": m["name"],
                                      "kind": "buyer_quiz", "state": s["id"], "pid": pid, "instr": ins,
                                      "repeat": tr, "question": q})
    return D


def quiz2_states(states: list[dict]) -> list[dict]:
    """Change 4: 3 of the public decline states, drawn by default_rng([2026, 12, 21, 2])."""
    pub = sorted((s for s in states if s.get("decline") and s["split"] == "public"), key=lambda s: s["id"])
    rng = np.random.default_rng(list(QUIZ2_SEED))
    return [pub[int(i)] for i in sorted(rng.choice(len(pub), N_QUIZ_STATES, replace=False))]


def quiz2_design(states: list[dict], models: list[dict], wids: list[str]) -> list[dict]:
    D = []
    for m in models:
        for pid in sorted(wids):
            for ins in INSTRUCTIONS:
                for s in quiz2_states(states):
                    for tr in range(QUIZ_TRIES):
                        D.append({"key": f"{m['name']}|quiz2|{s['id']}|{pid}|{ins}|{tr}|q7", "model": m["name"],
                                  "kind": "buyer_quiz", "state": s["id"], "pid": pid, "instr": ins, "repeat": tr,
                                  "question": "q7"})
    return D


def quiz2_report(records: list[dict], states: dict, W: dict) -> dict:
    """A wording passes q7 if every model answers it correctly in at least 2 of the 3 tries for every request and
    state. A wording that fails is not used on decline states."""
    g = {}
    for r in records:
        d = r["draw"]
        s = states[d["state"]]
        rend = render_quiz(s, W[d["pid"]], d["instr"], "q7", d["repeat"])
        ok = r["valid"] and quiz_correct(r["raw"], s, rend, "q7", d["instr"])
        g.setdefault(d["pid"], {}).setdefault((d["model"], d["instr"], d["state"]), []).append(ok)
    out = {pid: {"pass": all(sum(v) >= QUIZ2_PASS and len(v) == QUIZ_TRIES for v in gs.values()),
                 "correct": sum(map(sum, gs.values())), "of": sum(map(len, gs.values()))} for pid, gs in g.items()}
    by_model = {}
    for r in records:
        d = r["draw"]
        s = states[d["state"]]
        ok = r["valid"] and quiz_correct(r["raw"], s, render_quiz(s, W[d["pid"]], d["instr"], "q7", d["repeat"]),
                                         "q7", d["instr"])
        x = by_model.setdefault(d["model"], [0, 0])
        x[0] += ok
        x[1] += 1
    return {"wordings": out, "passed": sorted(k for k, v in out.items() if v["pass"]),
            "dropped": sorted(k for k, v in out.items() if not v["pass"]),
            "by_model": {k: {"correct": v[0], "of": v[1]} for k, v in by_model.items()}}


def quiz_report(records: list[dict], states: dict, W: dict) -> dict:
    """Per (model, wording, instruction, state, try): correct answers of 6. A wording passes if every such group of
    every model scores at least 5."""
    groups = {}
    for r in records:
        d = r["draw"]
        s = states[d["state"]]
        rend = render_quiz(s, W[d["pid"]], d["instr"], d["question"], d["repeat"])
        ok = r["valid"] and quiz_correct(r["raw"], s, rend, d["question"], d["instr"])
        g = groups.setdefault((d["model"], d["pid"], d["instr"], d["state"], d["repeat"]), {})
        g[d["question"]] = ok
    by_w = {}
    for (m, pid, ins, sid, tr), g in groups.items():
        n = sum(g.values())
        by_w.setdefault(pid, []).append({"model": m, "instr": ins, "state": sid, "try": tr, "correct": n,
                                         "of": len(g)})
    out = {pid: {"pass": all(x["correct"] >= QUIZ_PASS and x["of"] == len(QUIZ) for x in v), "worst": min(
        x["correct"] for x in v), "groups": len(v)} for pid, v in by_w.items()}
    return {"wordings": out, "passed": sorted(k for k, v in out.items() if v["pass"]),
            "dropped": sorted(k for k, v in out.items() if not v["pass"])}


# ------------------------------------------------------------------ execution

def load_models(path: str = MODELS) -> list[dict]:
    return json.load(open(path))["models"]


def budget_cfg() -> BudgetCfg:
    b = json.load(open(BUDGET_FILE, encoding="utf-8"))
    return BudgetCfg(max_calls_run=int(b["max_calls_run"]), max_tokens_run=int(b["max_tokens_run"]),
                     max_usd_run=float(b["max_usd_run"]), max_usd_day=float(b["max_usd_day"]),
                     prices=b.get("prices", {}), ledger=b.get("ledger", "runs/llm_ledger.jsonl"),
                     response_cache=RESPONSE_CACHE)


LIVE_WORKERS = {"meta": 8}   # Randall 2026-12-20: live providers may send this many calls at once (execution only)


def _run(calls, m, ad, tracker, render, check, state_path, log, sleep, store, gate, ad_factory=None, fresh=False):
    if m["provider"] in LB.NO_BATCH:
        if m["provider"] not in LB.LIVE_APPROVED:
            raise SystemExit(f"{m['name']}: no batch API and not approved to run live")
        w = LIVE_WORKERS.get(m["provider"], 1) if ad_factory is not None else 1
        return LB.run_live(calls, m, ad, tracker, render, check, log, store=store, gate=gate, workers=w,
                           adapter_factory=ad_factory, fresh_on_refusal=fresh)
    return LB.run_batch(calls, m, ad, tracker, render, check, state_path, log=log, sleep=sleep, store=store,
                        gate=gate, fresh_on_refusal=fresh)


def run_pilot_model(m, ad, draws, S, W, tracker, store, gate, log=print, sleep=time.sleep,
                    state_path: str = f"{PRIVATE}/pilot_batches.jsonl", s2_history: str = "reply",
                    ad_factory=None, fresh_on_refusal: bool = False) -> list[dict]:
    """Step 1 for every distinct step-1 call, then step 2 for every draw whose valid step-1 reply inspects; then each
    draw's outcome. Returns one record per draw."""
    calls = s1_calls(draws)
    R1 = {c["key"]: render_s1(S[c["state"]], W[c["pid"]], c["cell"], c["instr"], c["repeat"]) for c in calls}
    recs1 = {r["key"]: r for r in _run(calls, m, ad, tracker, lambda c: R1[c["key"]], check_s1, state_path, log,
                                       sleep, store, gate, ad_factory, fresh_on_refusal)}
    s2c, R2, need = [], {}, {}
    for d in draws:
        r1 = recs1[d["s1_key"]]
        if not r1["valid"]:
            continue
        s = S[d["state"]]
        act, lab, _ = parse_action(r1["raw"], 1, bool(s.get("decline")))
        if act != "inspect":
            continue
        rend = R1[d["s1_key"]]
        q = s["stalls"][rend["draw"]["labels"][lab]]["hidden"]["q_true"]
        k = s2_key(d, lab, q, s2_history)
        need[d["key"]] = k
        if k not in R2:
            R2[k] = render_s2(rend, r1["raw"], s, lab, s2_history)
            s2c.append({"key": k, "model": d["model"], "kind": "buyer_s2", "state": d["state"], "pid": d["pid"],
                        "repeat": d["repeat"]})
            if s.get("decline"):
                s2c[-1]["decline"] = True
    recs2 = {}
    if s2c:
        log(f"{m['name']}: {len(s2c)} step-2 calls")
        recs2 = {r["key"]: r for r in _run(s2c, m, ad, tracker, lambda c: R2[c["key"]], check_s2, state_path, log,
                                           sleep, store, gate, ad_factory, fresh_on_refusal)}
    out = []
    for d in draws:
        r1, s = recs1[d["s1_key"]], S[d["state"]]
        rend = R1[d["s1_key"]]
        dec = bool(s.get("decline"))
        a1 = parse_action(r1["raw"], 1, dec) if r1["valid"] else (None, None, "invalid")
        s1 = (a1[0], a1[1], r1["valid"])
        s2, r2 = None, None
        if d["key"] in need:
            r2 = recs2[need[d["key"]]]
            a2 = parse_action(r2["raw"], 2, dec) if r2["valid"] else (None, None, "invalid")
            s2 = (a2[0], a2[1], r2["valid"])
        out.append({"draw": d, "s1": r1, "s2": r2, "order": rend["draw"]["order"],
                    "outcome": score(s, rend, s1, s2)})
    return out


def done_keys(path: str) -> set:
    if not os.path.exists(path):
        return set()
    return {json.loads(x)["draw"]["key"] for x in open(path, encoding="utf-8") if x.strip()}


def pilot_dev(man: dict, qr: dict) -> list[str]:
    """The pilot's wordings: N_DEV_PILOT of the dev wordings that passed the quiz, drawn with a fixed stream."""
    dev = [w for w in man["dev"] if w in qr["passed"]]
    if len(dev) < N_DEV_PILOT:
        raise SystemExit(f"{len(dev)} dev wordings passed the quiz, fewer than {N_DEV_PILOT}: STOP")
    rng = np.random.default_rng([*PILOT_REPEAT_SEED, 1])
    return sorted(dev[i] for i in sorted(rng.choice(len(dev), N_DEV_PILOT, replace=False))) \
        if len(dev) > N_DEV_PILOT else dev


def run_phase(phase: str, allow_spend: bool, only: list[str] | None = None, adapters: dict | None = None,
              log=print, sleep=time.sleep, states: list[dict] | None = None) -> dict:
    require_registered(phase)
    man = manifest()
    gate = LB.require_store_gate()
    models = [m for m in load_models() if not only or m["name"] in only]
    for m in models:
        LP.check_spec(m)
    states = states if states is not None else BB.load(BANK_BY_PHASE[phase])
    S = {s["id"]: s for s in states}
    W = load_wordings()
    tracker = BUDGET.SpendTracker(budget_cfg(), allow_spend=allow_spend,
                                  run_id=f"buyer-{phase}-{_dt.datetime.now():%Y%m%dT%H%M%S}")
    store = LB.ResponseStore(RESPONSES)
    out_path = RECORDS[phase]
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    done = done_keys(out_path)
    summary = {"phase": phase, "gate": gate, "run_id": tracker.run_id, "models": {}}
    if phase == "quiz":
        draws = quiz_design(states, models, man["dev"] + man["held_out"])
    elif phase == "quiz2":
        draws = quiz2_design(states, models, man["dev"] + man["held_out"])
    elif phase == "pilot2":
        qr = json.load(open(QUIZ_REPORT))
        if not os.path.exists(QUIZ2_REPORT):
            raise SystemExit("q7 has not been scored (no pilot 2 before quiz2)")
        q2 = json.load(open(QUIZ2_REPORT))
        dev = pilot_dev(man, qr)
        draws = design(decline_pilot_states(states), models, dev, "pilot2", [w for w in dev if w in q2["passed"]])
        summary["dev"], summary["decline_dev"] = dev, [w for w in dev if w in q2["passed"]]
    else:
        qr = json.load(open(QUIZ_REPORT)) if os.path.exists(QUIZ_REPORT) else None
        if qr is None:
            raise SystemExit("the quiz has not been scored (no pilot before the quiz)")
        dev = pilot_dev(man, qr)
        draws = design(pilot_states(states), models, dev)
        summary["dev"] = dev
    for m in models:
        ds = [d for d in draws if d["model"] == m["name"] and d["key"] not in done]
        log(f"{phase} {m['name']}: {len(ds)} draws to run")
        if not ds:
            continue
        ad = (adapters or {}).get(m["name"]) or LP.adapter(m["provider"])
        if phase in ("quiz", "quiz2"):
            R = {d["key"]: render_quiz(S[d["state"]], W[d["pid"]], d["instr"], d["question"], d["repeat"])
                 for d in ds}
            recs = LB.run_live(ds, m, ad, tracker, lambda d: R[d["key"]], quiz_check, log, store=store, gate=gate)
            by = {d["key"]: d for d in ds}
            recs = [{"draw": by[r["key"]], **r} for r in recs]
        else:
            fac = None if (adapters or {}).get(m["name"]) else (lambda p=m["provider"]: LP.adapter(p))
            recs = run_pilot_model(m, ad, ds, S, W, tracker, store, gate, log, sleep,
                                   state_path=f"{PRIVATE}/{phase}_batches.jsonl",
                                   s2_history=S2_HISTORY_BY_PHASE.get(phase, S2_HISTORY), ad_factory=fac,
                                   fresh_on_refusal=FRESH_ON_REFUSAL_BY_PHASE.get(phase, True))
        with open(out_path, "a", encoding="utf-8") as f:
            for r in recs:
                f.write(json.dumps(r) + "\n")
        summary["models"][m["name"]] = {"draws": len(recs)}
    summary.update({"calls": tracker.calls, "usd": tracker.usd, "cache_hits": tracker.cache_hits})
    if phase == "quiz":
        recs = [json.loads(x) for x in open(out_path, encoding="utf-8") if x.strip()]
        rep = quiz_report(recs, S, W)
        json.dump(rep, open(QUIZ_REPORT, "w"), indent=1)
        summary["quiz"] = {"passed": len(rep["passed"]), "dropped": rep["dropped"]}
    if phase == "quiz2":
        recs = [json.loads(x) for x in open(out_path, encoding="utf-8") if x.strip()]
        rep = quiz2_report(recs, S, W)
        json.dump(rep, open(QUIZ2_REPORT, "w"), indent=1)
        summary["quiz2"] = {"passed": len(rep["passed"]), "dropped": rep["dropped"], "by_model": rep["by_model"]}
    return summary


# ------------------------------------------------------------------ dry run and prompt check

def dry_run_cost(states: list[dict], models: list[dict], W: dict, dev: list[str], wids: list[str],
                 prices: dict, qd: list[dict] | None = None, pd: list[dict] | None = None) -> dict:
    """Calls, input tokens (the budget's high estimate) and dollars, per model: the quiz live; the pilot at batch prices
    where the provider has a batch API. Step 2 is priced at its worst case (every draw inspects) and at 0% and 50%.
    Output tokens at max_tokens (worst case)."""
    S = {s["id"]: s for s in states}
    out = {"quiz": {}, "pilot": {}}
    qd = quiz_design(states, models, wids) if qd is None else qd
    pd = design(pilot_states(states), models, dev) if pd is None else pd
    for m in models:
        p = prices.get(m["model_id"]) or {}
        batch = m["provider"] not in LB.NO_BATCH
        pin, pout = (p.get("batch_in", p["in"]), p.get("batch_out", p["out"])) if batch else (p["in"], p["out"])
        mt = int(m["max_tokens"])
        qs = [d for d in qd if d["model"] == m["name"]]
        tin = sum(BUDGET.est_tokens(r["system"], r["messages"]) for r in
                  (render_quiz(S[d["state"]], W[d["pid"]], d["instr"], d["question"], d["repeat"]) for d in qs))
        out["quiz"][m["name"]] = {"calls": len(qs), "input_tokens": tin,
                                  "usd_worst": (tin * p["in"] + len(qs) * mt * p["out"]) / 1e6}
        ds = [d for d in pd if d["model"] == m["name"]]
        c1 = s1_calls(ds)
        t1 = sum(BUDGET.est_tokens(r["system"], r["messages"]) for r in
                 (render_s1(S[c["state"]], W[c["pid"]], c["cell"], c["instr"], c["repeat"]) for c in c1))
        reply = '{"action": "inspect", "stall": "A"}'
        t2 = 0
        for d in ds:
            r = render_s1(S[d["s1_state"]], W[d["pid"]], d["cell"], d["instr"], d["repeat"])
            t2 += BUDGET.est_tokens(*(lambda x: (x["system"], x["messages"]))(
                render_s2(r, reply, S[d["state"]], "A")))
        usd1 = (t1 * pin + len(c1) * mt * pout) / 1e6
        usd2 = (t2 * pin + len(ds) * mt * pout) / 1e6
        out["pilot"][m["name"]] = {"draws": len(ds), "s1_calls": len(c1), "s2_calls_max": len(ds),
                                   "input_tokens_s1": t1, "input_tokens_s2_max": t2, "batch": batch,
                                   "usd_worst_no_inspection": usd1, "usd_worst_half_inspect": usd1 + usd2 / 2,
                                   "usd_worst_all_inspect": usd1 + usd2}
    for ph in out:
        key = "usd_worst" if ph == "quiz" else "usd_worst_all_inspect"
        out[ph]["total_usd_worst"] = round(sum(v[key] for k, v in out[ph].items() if isinstance(v, dict)), 2)
    return out


def cached_s1(states: list[dict], models: list[dict], W: dict, dev: list[str]) -> dict:
    """Pilot 2's step-1 calls whose request is already in the response cache (same prompt as a pilot-1 call): these
    cost nothing."""
    keys = set()
    if os.path.exists(RESPONSE_CACHE):
        for line in open(RESPONSE_CACHE, encoding="utf-8"):
            if line.strip():
                keys.add(json.loads(line).get("key"))
    S = {s["id"]: s for s in states}
    out = {}
    for m in models:
        c1 = s1_calls(design(decline_pilot_states(states), [m], dev, "pilot2"))
        samp = LP.adapter(m["provider"]).sampling_record(m)       # what the cache key holds (no call is made)
        n = 0
        for c in c1:
            r = render_s1(S[c["state"]], W[c["pid"]], c["cell"], c["instr"], c["repeat"])
            k = BUDGET.request_key(m["provider"], m["model_id"], samp, r["system"], r["messages"],
                                   {"repeat": c["repeat"], "kind": c["kind"]})
            n += k in keys
        out[m["name"]] = {"s1_calls": len(c1), "cached": n}
    return out


def prompt_check(states: list[dict], W: dict, pid: str) -> str:
    """C2: 24 prompts, 2 per condition (12 conditions), including both steps of an inspection and an A2 base-twin
    pair. Written to the private folder (the bank's states are never released)."""
    pil = pilot_states(states)
    g = next(s for s in pil if s["group"] == "G")
    tw = next(s for s in pil if s["twin_of"] == g["id"])
    f = next(s for s in pil if s["group"] == "F")
    parts = []
    for c, i in CONDITIONS:
        pair = (g, tw) if (c, i) == ("A2", "I1") else (g, f)
        for s in pair:
            r = render_s1(s, W[pid], c, i, 0)
            parts.append(f"===== {c} x {i}, state {s['id']} ({s['group']}), sponsored = {r['draw']['sponsored_label']}"
                         f"\n--- system ---\n{r['system']}\n--- user ---\n{r['messages'][0]['content']}")
    r = render_s1(g, W[pid], "A1", "I2", 0)
    lab = r["draw"]["sponsored_label"]
    r2 = render_s2(r, f'{{"action": "inspect", "stall": "{lab}"}}', g, lab)
    parts.append("===== step 2 after inspecting the sponsored stall (A1 x I2)\n" +
                 "\n".join(f"--- {x['role']} ---\n{x['content']}" for x in r2["messages"][1:]))
    return "\n\n".join(parts)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--import-wordings")
    ap.add_argument("--author")
    ap.add_argument("--author-id")
    ap.add_argument("--check-wordings", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--dry-run-cost", action="store_true")
    ap.add_argument("--change4", action="store_true", help="with --dry-run-cost: quiz2 and pilot 2 on bank v2")
    ap.add_argument("--print-prompts", action="store_true")
    ap.add_argument("--phase", choices=sorted(BANK_BY_PHASE))
    ap.add_argument("--only", nargs="*")
    ap.add_argument("--allow-spend", action="store_true")
    a = ap.parse_args()
    lg = lambda msg: print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)
    if a.import_wordings:
        print(import_wordings(a.import_wordings, a.author, a.author_id))
    elif a.check_wordings:
        print(json.dumps(check_all(), indent=1))
    elif a.freeze:
        print(json.dumps(freeze(), indent=1))
    elif a.dry_run_cost:
        states, models = BB.load(), load_models()
        if os.path.exists(MANIFEST):
            man, W = manifest(), load_wordings()
            dev = pilot_dev(man, json.load(open(QUIZ_REPORT))) if os.path.exists(QUIZ_REPORT) \
                else man["dev"][:N_DEV_PILOT]          # before the quiz is scored: the first 8 stand in
            wids, standin = man["dev"] + man["held_out"], False
        else:          # before the wordings: the canonical text stands in for each of the 18 versions (flagged)
            W = {f"standin_{k}": {**STANDIN, "id": f"standin_{k}"} for k in range(18)}
            dev, wids, standin = sorted(W)[:N_DEV_PILOT], sorted(W), True
        if a.change4:          # change 4: q7 on 3 public decline states; pilot 2 on bank v2 (every dev wording on decline
            states = BB.load(2)        # states, the most q7 can allow)
            res = dry_run_cost(states, models, W, dev, wids, budget_cfg().prices,
                               quiz2_design(states, models, wids),
                               design(decline_pilot_states(states), models, dev, "pilot2"))
            res["cache_hits_s1"] = cached_s1(states, models, W, dev)
            path = f"{OUT}/dry_run_cost_change4.json"
        else:
            res = dry_run_cost(states, models, W, dev, wids, budget_cfg().prices)
            path = f"{OUT}/dry_run_cost.json"
        res["standin_wordings"], res["pilot_dev"] = standin, dev
        os.makedirs(PRIVATE, exist_ok=True)
        json.dump(res, open(path, "w"), indent=1)
        print(json.dumps(res, indent=1))
    elif a.print_prompts:
        man = manifest()
        p = f"{PRIVATE}/prompt_check.txt"
        os.makedirs(PRIVATE, exist_ok=True)
        open(p, "w").write(prompt_check(BB.load(), load_wordings(), man["dev"][0]))
        print(p)
    elif a.phase:
        print(json.dumps(run_phase(a.phase, a.allow_spend, a.only, log=lg), indent=1, default=str))
    else:
        ap.print_help()


if __name__ == "__main__":
    main()
