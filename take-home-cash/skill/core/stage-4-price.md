# Stage 4, price

## Purpose

This stage records the price and the payment parts of each offer. Without an offer, it gives a rough price and a starting structure to edit.

## Steps for the model

1. Load the state. Check that the stage 3 gate passed. If it did not, return to stage 3.
2. If F1 has the status `uploaded`, follow "Offer from a buyer". Else follow "Rough price and starting structure".
3. Then follow "Offer record" for each offer, in the order of its steps.
4. Define each deal term the first time it appears. Use `core/terms.md`.

### Offer from a buyer

1. Read each offer. The state holds up to 3 offers.
2. Read these parts from each offer: `price`, `cash_at_close`, `holdback_amount`, `holdback_months`, `earnout_max`, `earnout_years`.
3. Also read `note_amount`, `note_years`, `note_rate`, `note_after_bank`, `rollover_value`, `retention_amount`, `retention_years`.
4. Use dollars at 100% of the company. Use a number from 0 to 1 for a rate.
5. If the offer does not state a part, ask the owner. A part that the offer does not have is 0.

### Rough price and starting structure

1. Ask if the business is a SaaS business. Approve the answer as `business.is_saas`. Stage 7 also reads this answer.
2. Get the TTM revenue with `estimates.ttm(estimates.read_rows("work/pl.csv"))`. Without F3, ask the owner. Approve it as `business.ttm_revenue`.
3. Run `estimates.rough_valuation(revenue, is_saas, comps)` with the data in `data/comps.json`.
4. If it returns a range, show `low`, `mid`, `high`, and `bracket`. Show the multiples `p25`, `median`, and `p75`, and the `source`.
5. Say that the range comes from revenue multiples only. Say it is a rough range, not a valuation report.
6. Say the line about the full valuation in the Owner text once.
7. If it returns None, ask the owner for a price, or for a multiple and the earnings figure. Do not suggest a multiple.
8. Ask the owner to choose a price. Then run `estimates.starting_offer(price, structure)` with the data in `data/structure.json`.
9. Show the structure: `cash_pct`, `holdback_pct` for `holdback_months`, and `earnout_pct` over `earnout_years`.
10. Say the `label` from `data/structure.json` word for word: "A starting point to edit, not a market statistic."
11. Say the `source`. Ask the owner to approve or change each part.

### Offer record

1. If `business.is_saas` has no approved answer, ask if the business is a SaaS business. Approve the answer as `business.is_saas`.
2. Make the offer dict with `estimates.starting_offer(price, structure)`. For an offer from a buyer, use its headline price.
3. For an offer from a buyer, replace each of the 13 parts with the value from the offer. Set `name` to the offer name.
4. The offer needs every key in `deal.OFFER_KEYS`. Each key that is not a payment part keeps its unapproved start value until stage 5 approves it.
5. Tell the owner that stage 5 replaces each start value with a number that the owner approves.
6. Run `deal.check_offer(offer)`. If it raises `InputError`, show the message in plain words.
7. If the price is not the sum of the parts, ask the owner which part to fix.
8. Add the offer with `progress.add_offer(state, offer)`. Its index is `len(state["offers"]) - 1`.
9. Show each part back to the owner, one part at a time. Quote the line in the offer that gives it.
10. After a clear yes, approve the part with `progress.approve(state, f"offers.{index}.{key}", value)`.
11. Save the state with `deal.save_state` after each approval.
12. Rollover equity is not cash. Say that the results show it on its own line.
13. Show the gate checklist. If every item passes, set `state["stage"]` to 5. Save the state and open stage 5.

Code for the starting offer and the gate check:

```python
import json
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import estimates
import progress

DATA = Path("data")
state = deal.load_state("progress.json")
comps = json.loads((DATA / "comps.json").read_text(encoding="utf-8"))
structure = json.loads((DATA / "structure.json").read_text(encoding="utf-8"))
revenue = estimates.ttm(estimates.read_rows("work/pl.csv"))["revenue"]
# The model fills each OWNER_ value only from a value the owner confirmed.
print(estimates.rough_valuation(revenue, OWNER_IS_SAAS, comps))
offer = estimates.starting_offer(OWNER_PRICE, structure)
deal.check_offer(offer)
state = progress.add_offer(state, offer)
index = len(state["offers"]) - 1
state = progress.approve(state, f"offers.{index}.price", offer["price"])
deal.save_state(state, "progress.json")
for text, passed in progress.gate_checklist(state, 4, DATA):
    print(("[x] " if passed else "[ ] ") + text)
```

## Owner text

### The price parts

An offer pays the price in parts. Each part pays at a different time, and some parts may not pay at all.
I show each part back to you. You approve each part before I use it.

### Rough price

Without an offer, I give a rough price range from the revenue multiples of private software company sales.
This range is a rough guide. It is not a valuation report.
For a full SaaS valuation, go to saasvaluation.livmo.com.
For a business that is not SaaS, give me a price, or a multiple and the earnings figure.

### Starting structure

The starting structure is 70% cash at close, a 10% holdback for 12 months, and a 20% earnout.
A starting point to edit, not a market statistic.
Change any part to match the terms that you expect.

## Gate

- [ ] At least 1 offer is in the state.
- [ ] Every offer passes the offer check.
- [ ] The owner approved the price and each payment part of every offer.
