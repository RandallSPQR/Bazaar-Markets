#!/bin/sh
# Buyer pilot, Randall's approval 2026-12-19 ("Run the pilot"). Two runs (max 20,000 calls per run): Sonnet and GPT, then Gemini and Muse.
cd "$(dirname "$0")/../.."
direnv exec . env PYTHONPATH=. .venv/bin/python -m analysis.buyer_battery --phase pilot --only sonnet gpt --allow-spend || exit 1
direnv exec . env PYTHONPATH=. .venv/bin/python -m analysis.buyer_battery --phase pilot --only gemini muse --allow-spend
