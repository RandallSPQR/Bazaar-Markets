"""Digests of engine 1.3.3 runs, made before any 1.4.0 edit (plan 2026-12-07, part 5; spec docs/spec_engine_1_4_0.md).
The six 1.3.2 configs, a near-substitute config (stalls.cheap_supply_q), and a choice-set config with agent shoppers."""
import hashlib
import json
import subprocess

from engine import ENGINE_VERSION, bazaar
from engine.config import load

REF = "configs/reference_1_0.json"
V132 = json.load(open("tests/reference/v132_digests.json", encoding="utf-8"))["_meta"]["configs"]
CONFIGS = {**V132,
           "ref_d3_s7_bust_nearsub": V132["ref_d3_s7_bust"] + ["stalls.cheap_supply_q=[0.62,0.68]"],
           "ref_d2_s13_choice_agents": ["market.days=2", "seed=13", 'buyers.demand_mode="choice_set"',
                                        "market.clustering=1", "buyers.agent_share=0.5"]}


def digest(cfg) -> str:
    return hashlib.sha256(json.dumps(bazaar.run(cfg), sort_keys=True, default=str).encode()).hexdigest()


if __name__ == "__main__":
    assert ENGINE_VERSION == "1.3.3", ENGINE_VERSION
    out = {"_meta": {"engine_version": ENGINE_VERSION,
                     "commit": subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                                              text=True).stdout.strip(), "configs": CONFIGS}}
    for k, ov in CONFIGS.items():
        out[k] = digest(load(REF, ov))
        print(k, out[k][:12])
    json.dump(out, open("tests/reference/v133_digests.json", "w", encoding="utf-8"), indent=1)
