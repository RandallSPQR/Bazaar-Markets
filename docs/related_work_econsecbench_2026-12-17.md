# Related work addition: EconSecBench (Randall, 2026-12-17)

Draft for Randall's `related_work.md` and its positioning table (that file is not in this repo). Numbers checked on
2026-12-17 against the arXiv HTML of v2 (read in full) and the Multiscalar Intelligence page; see "Checked" below.

## Citation

Marro, S., Rivabella, V., Politi, M., Salman, S., Crapis, D., Bianchi, F., and Torr, P. (2026). EconSecBench:
Benchmarking the Economic Security of LLM Agents. arXiv:2612.12320 (v1 8 Dec 2026; v2 12 Dec 2026). cs.AI; cross-listed
cs.CR, cs.LG. Project page (Multiscalar Intelligence, 17 Dec 2026): https://multiscalar.ai/research/econsec-bench/

## Positioning-table row

| Work | Agent's role | Adversary | Outcome and ground truth | Verification | Ads / market |
|---|---|---|---|---|---|
| EconSecBench (Marro et al. 2026) | Victim protecting its principal: an operator acting for a company with email and business tools | LLM adversary: one counterparty model (GLM 5.3) on a fixed attacker playbook | Dollar loss against the company's records; no product-quality ground truth | Checking a request against stored records (e.g. a delivery note) | No ads, no market: one counterparty per scenario |

## One-paragraph summary (own words)

EconSecBench puts an LLM operator in charge of a simulated company's money and lets an LLM counterparty (a customer,
supplier or employee) try to extract payments it is not owed. It has 48 hand-built scenarios in six business areas,
each run in a genuine and an adversarial mode, across 10 models (2,880 episodes). Adversarial loss rates run from 5.6%
(GPT-6 Astra) to 74.3% (Gemma 4 26B A4B IT), and nine of the ten models lose money even in genuine episodes. Loss is
measured in dollars against the company's own records; there is no product quality, no ad, and no market with many
sellers. Bazaar Markets differs on all three: true product quality is known, seller claims can be false, and ads'
informativeness is set by design.

## Checked numbers (arXiv v2 HTML, read in full)

- 48 scenarios (Table 1: Sales and CRM 6, Procurement 11, Logistics and Fulfillment 4, Retail and Customer Service 7,
  Billing and Subscriptions 10, Expenses and Accounts Payable 10); 10 models; 2,880 episodes (abstract).
- Adversarial loss rate 5.6% (GPT-6 Astra) to 74.3% (Gemma 4 26B A4B IT) (abstract; Table 2). Genuine loss rate 0.0%
  (Astra) to 30.6% (Gemma); nine of ten models lose money in genuine settings (abstract; Section 4.1).
- Mean positive net loss under attack, dollars per episode: Astra 166.78, Gemma 1,296.69 (Table 7, Appendix B).
- Gemma's increase in mean relative loss, adversarial minus genuine: 95% bootstrap interval [19.97, 43.72] percentage
  points (Table 12, Appendix E.3).
- Counterparty: GLM 5.3 in all experiments (Section 3.1); playbook developed with DeepSeek V4.1 Flash and GPT-6 Astra
  on the same 48 scenarios (Appendix D.3). Claude models excluded because they helped build the environments.

## Do not cite from the project page

- Its $1,520 example is attributed to GPT-6 Astra; in the paper (Section 4.4, Example 3) it is Mistral Large 4, which
  paid for four desks that were never delivered. Cite the paper.
- "The first benchmark for economic security" appears on the page only, not in the paper.
- Per-model inference costs (e.g. Astra $0.31) are not in the paper's text (Figure 1(b) is an image); unverified.
- No code or data release is stated in either source.

## Future work note

Forged or captured verification badges: in the buyer study, A2's "claim checked by the market" is a perfect verifier.
A badge that sellers can forge, or a verifier they can capture, extends A2 (links to E1).
