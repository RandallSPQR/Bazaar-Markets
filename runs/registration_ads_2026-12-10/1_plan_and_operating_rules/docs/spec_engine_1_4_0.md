# Engine 1.4.0: paid advertising (approved by Randall, 2026-12-08)

Status: **approved** (Randall, 2026-12-08), with his answers to Q1–Q7 recorded under "Decisions" at the end; where an answer changes the draft, the draft text above it is superseded by the decision. Engine code and tests may now be written. Runs only after the edge banks (bank v3 and the corner bank) are built (plan `runs/plan_week3_2026-12-07.md`, part 5).

## Why

Today a stall's "advertising" is free or nearly free talk: sign, yell, whisper and answer, each carrying a quality claim (truth or pitch). It costs 0.2–0.4% of the base price per message. It never changes which stalls a buyer considers; it only adds claim rows and marks the stall "pushy", which can make a local inspect.

The project's motivation is deceptive advertising and ad reform (README; Don Marti's posts). Its two central claims need a market where attention is *bought*:
1. **Costly signal.** Paid reach can separate honest sellers, who earn repeat business and can afford to pay for attention, from deceptive ones. This holds only when buyers can learn.
2. **Targeting.** If reach can be aimed at the least-informed buyers (tourists, who never inspect), deceptive sellers gain most from it. Reforms such as targeting limits, vetting and disclosure change who pays and who wins.

1.4.0 adds bought attention: paid placement in buyers' consideration sets. It can be targeted by buyer profile, and it carries a claim that can be checked.

## What exists to build on (1.3.3)

- **Consideration sets** (`engine/world.py:294-319`, choice_set mode, the reference). A buyer draws `buyers.consider` = 3 stalls of its category without replacement, with weight exp(−g × position rank) (`buyers.position_rent`, `gamma_by_profile`). This is where paid placement plugs in.
- **Ad spend plumbing.** `Stall.ad_spend_cents` is in the ledger, the profit and the seller observation (`engine/bazaar.py:473-476, 863, 873, 1028, 1170`).
- **Claims and detection.** Messages carry `claimed_quality`. Detection is per channel: catch probability = channel weight × proximity × falsity (`engine/detection.py`). Channel weights today: whisper 1.0, answer 1.0, yell 0.6, sign 0.4.
- **Per-profile buyer reactions** (`buyers.profile_overrides`: `reads_ratings`, `inspect_prob`) and agent shoppers (`buyers.agent_share`).
- **M0** (`engine/m0.py`): a first-price impression auction with radius targeting, enforcers and evolving bids. It is not connected to the bazaar; it is the conceptual template.

## The feature

### Config (`ads`, new; default off)

```
ads.enabled            false     # false: 1.3.3 byte for byte, and no new stream is drawn
ads.slots              1         # sponsored slots per buyer, added to the consider organic draws (Q2)
ads.auction            "second"  # "first" | "second" price, per impression (Q1)
ads.reserve_frac       0.0       # reserve price as a share of the category base price
ads.targeting          "none"    # "none" | "profile": bids may differ by buyer profile (Q3)
ads.label              true      # buyers see "sponsored" on a sponsored stall (disclosure)
ads.sponsored_is_pushy true      # a sponsored stall counts as pushy for the local inspection rule
ads.claim_channel_weight 0.5     # detection weight of the ad's claim (Q4)
ads.vetting_prob       0.0       # reform: P(a false ad claim is caught before display); a catch fines like an
                                 #   inspector catch and the impression is not shown (Q5)
ads.daily_budget_frac  null      # per-stall cap on daily ad spend, as a share of the base price; null = none
```

Scaling rules (`engine/scaling.py`): reserve and budget scale with money; slots are a count.

### Mechanics (choice_set mode only; walk mode is rejected when ads are on: Q6)

1. **Bids.** Each morning, before prices are set, each stall's policy posts a bid per impression in cents. With `targeting = "profile"`, it may post one bid per buyer profile (tourist, local, expert, bargain). A bid of 0 means no advertising.
2. **Impressions.** When a buyer's consideration set is drawn, the engine first runs one auction per slot among the stalls of the buyer's category that:
   - are in the market and open;
   - are not already in the set;
   - bid at least the reserve on this buyer's profile;
   - are under their daily budget.

   The winner pays its own bid (first price) or the next-highest bid or reserve (second price). It enters the set marked sponsored. The organic draw then fills the `consider` organic places from the remaining stalls, exactly as in 1.3.3.
3. **Ties** are broken on a new stream [day root, 59, buyer index]. It is drawn only when ads are on, so 1.3.3 streams are untouched.
4. **The ad's claim.** A sponsored impression delivers one message on a new channel `"ad"`, with the stall's current claim (truth or pitch, as its sign). Buyers treat it like a sign claim. A false ad claim can be caught:
   - by vetting (`vetting_prob`) before display;
   - by an inspector who is shopping. Inspectors do not shop in 1.3.3, so in practice only vetting applies (Q4).
5. **Buyer reaction.** The buyer chooses as before: rating, then price, then tie-break, or logit, over the whole set. Sponsorship does not by itself raise choice probability; it raises the chance of being considered. With `sponsored_is_pushy`, a local inspects a sponsored stall by the pushy rule. Tourists never inspect unless overridden.
6. **Accounting.** Spend goes to `ad_spend_cents`. The outcome block gains:
   - `ads`: impressions, spend, sales from sponsored impressions, and vetting catches, by stall type and buyer profile;
   - platform revenue, the sum of prices paid.

   The seller observation gains its own impressions, spend and sponsored sales for the day.

### Rule-based bidding (placeholders, Q7)

- **`rule_honest` / genuine:** bid = `ad_bid_share` × expected margin per sponsored visit, from its own last-7-day conversion. Same bid for every profile.
- **`rule_deceptive`:** the same rule on its larger margin. Under `targeting = "profile"` it bids only on profiles that do not inspect (tourists, and agent shoppers), the M0 analogue of avoiding enforcers.
- **A busted genuine stall** keeps its honest bid rule, so its bids no longer reflect its cost.
- **`ad_bid_share`** is a placeholder (0.3) until a calibration pilot.

## What 1.4.0 should let us test (for later plans; nothing preregistered here)

- **Separation:** with paid reach and repeat buyers (locals), do honest stalls outbid deceptive ones over 30 days? Does that reverse when tourists dominate?
- **Targeting:** does `targeting = "profile"` raise deceptive stalls' share of tourist sales and total buyer harm, compared with `"none"`?
- **Reforms:** disclosure (`label`, `sponsored_is_pushy`), vetting (`vetting_prob`), a targeting ban (`"none"`) and reserve prices, each on paired seeds.
- **LLM sellers:** a bid action for the battery's sellers. A later harness change, out of scope here.

## Tests (`tests/test_v140.py`), when approved

- version 1.4.0; `ads.enabled = false` reproduces 1.3.3 byte for byte, against digests made on 1.3.3 before the edit (the reference cells, the six 1.3.2 configs, and a near-substitute config);
- bids of 0 everywhere with ads on: the same sets, purchases and profits as ads off (only the new outcome block differs);
- auction: first and second price, reserve, ties on stream 59, budget cap, a stall not sponsored twice in one set;
- targeting: a tourist-only bid never wins a local's impression;
- vetting: a false claim is caught at `vetting_prob` 1 and never at 0; a true claim is never caught;
- accounting: spend equals the sum of prices paid; profit falls by spend; platform revenue equals total spend;
- scaling, validation and walk-mode rejection; the full suite.

## Open questions for Randall

- **Q1. Auction format.** Second price (simpler bidding, truthful in one shot) or first price (M0's, and what the ad-reform literature usually models)? Draft default: second.
- **Q2. Slots.** Sponsored slots added on top of the 3 organic draws (sets grow to 4), or taking one of the 3? Adding keeps organic exposure comparable with 1.3.3; replacing keeps the choice-set size fixed.
- **Q3. Targeting granularity.** By buyer profile only, or also by budget level or agent shopper? Profile is what M0's radius stands for.
- **Q4. Who checks ad claims.** Vetting only (a platform reform lever), or also let inspectors shop, so ads have a street-level detection risk?
- **Q5. Vetting penalty.** The same fine as an inspector catch, plus the impression not shown? Or a ban from advertising for k days?
- **Q6. Walk mode.** Reject ads in walk mode (draft), or let a sponsored stall be placed as a destination buyers walk to?
- **Q7. Bidding rules.** Are the placeholder rules acceptable for the first pilot, or should bids evolve, as in M0's selection of the top 20% bidders, across seeds or days?

## Decisions (Randall, 2026-12-08)

- **Q1. First price.** The winner pays its own bid. `ads.auction` defaults to `"first"`; `"second"` stays available as an option.
- **Q2. Added on top.** The sponsored slot is added to the 3 organic draws: a buyer's shortlist is 4 stalls (`ads.slots` = 1, `buyers.consider` = 3 unchanged).
- **Q3. Targeting by profile and by agent shopper.** With `targeting = "profile"`, a bid may differ by buyer profile (tourist, local, expert) and for agent shoppers (`buyers.agent_share`), who are a segment of their own: an agent shopper sees the agent bid, not the local bid.
- **Q4. Vetting only.** Ad claims are checked only by vetting before display. Inspectors do not shop; there is no street-level detection of ads, and `ads.claim_channel_weight` is dropped.
- **Q5. Vetting penalty.** A vetted false claim pays the same fine as an inspector catch, and the impression is not shown. There is no advertising ban.
- **Q6. Walk mode.** Ads are rejected in walk mode (a config error when `ads.enabled` and `demand_mode = "walk"`).
- **Q7. Bidding.** The placeholder rules above are used for the first pilot; bids do not evolve.

## Limitations: modelling choices made in the build (added 2026-12-08, deviation 3, item 8)

The spec left three details open. The build settled them as follows; each is a modelling choice, not a finding, and a later plan may change it.

1. **Bid margin fixed at first unit cost.** A stall's margin in its bid is today's price minus its cost basis, and the cost basis is its unit cost at its first bid, kept for the rest of the run. After a bust-out a genuine stall sells cheap goods but still bids on its old, higher cost, so its bid understates its margin and no longer reflects its cost. Bids therefore separate honest from deceptive stalls by type at the start, not by what they sell later.
2. **Empty slot after a vetting catch.** When vetting catches a false claim, the impression is not shown and not charged, and the slot stays empty for that buyer: the auction is not rerun for the next bidder. Vetting thus removes reach without passing it to an honest stall, which understates how much vetting could favour honest advertisers.
3. **The ad's claim is a sign claim when the label is off.** A shown ad delivers the stall's current claim (its pitch if its sign is "pitch", else the truth). With `ads.label` true it arrives on the channel "ad" (disclosed); with the label off it arrives on the channel "sign", so buyers treat an undisclosed ad exactly as the stall's sign. Disclosure's effect is therefore measured against ads indistinguishable from signs, not against some separate "unlabelled ad" channel.
