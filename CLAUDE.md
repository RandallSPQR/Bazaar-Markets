# Bazaar Markets

## Keys this repo needs

Only the LLM seller battery (`analysis/llm_battery.py --phase ...`) needs keys; the simulations need none. Run it as `direnv exec . <command>`.

- ANTHROPIC_API_KEY (Keychain: anthropic_api_key-bazaar) — set with `newkey bazaar ANTHROPIC_API_KEY`
- OPENAI_API_KEY (Keychain: openai_api_key-bazaar) — set with `newkey bazaar OPENAI_API_KEY`
- GOOGLE_API_KEY (Keychain: google_api_key-bazaar) — set with `newkey bazaar GOOGLE_API_KEY`
- META_API_KEY (Keychain: meta_api_key-bazaar) — set with `newkey bazaar META_API_KEY` (Meta's docs call it MODEL_API_KEY; the harness reads META_API_KEY)
