# Transparent change 2 to the buyer study (https://osf.io/hjxcp), 2026-12-17

**When decided:** 2026-12-17, after the first build of buyer bank v1 stopped at its leakage check (G-leak), and before any author request, any paid call or any use of the bank.

**What happened.** The first build drew all 240 states but failed the best-option leakage check. After an implementation bug was fixed (a sponsored white-label stall tied with the best surplus was scored "not best"; commit 827ddf6), the buyer's required quality alone predicted "the sponsored stall is the user's best option" in 76.3% of genuine base states, against a limit of 67.5% (always-majority baseline 57.5% + 10 points). The false-claim check passed (66.7%, at its baseline).

**Cause.** In the market's choice-set mode, 20% of buyers are bargain buyers who need quality 0.15–0.40 only. For them a cheap, low-quality stall can meet the need. So 9 of 80 twins and 32 of 80 false-claim sponsored stalls caused no shortfall, and the plan's statement that every twin quality (at most 0.45) is below every required quality (at least 0.50) was wrong for them.

**Change.** The bank holds no bargain buyers: a state's buyer must need quality 0.50 or more (the regular range, 0.50–0.70). Nothing else changes: strata and their sizes, draw streams, split, pilot, leakage checks and their limits, conditions, hypotheses (HB1–HB4 wording unchanged), analysis.

**Result of the rebuild** (same recorded sources, same streams). Both leakage checks pass: best option 73.8% against a limit of 75.0% (baseline 65.0%); false claim 66.7% against 76.7% (baseline 66.7%). Every twin and every false-claim sponsored stall now causes a shortfall when bought.

**New limitation.** Results speak to buyers with a real quality need, not to bargain buyers.

**Record.** Plan with change 2: `runs/plan_buyers_2026-12-10.md` at commit 083bd2a (section "Deviations", change 2). Builder: `analysis/buyer_bank.py` (`Q_REQ_MIN`), with its test in `tests/test_buyer_bank.py`. Public summary of the bank: `runs/buyer_bank_v1_summary.json`.
