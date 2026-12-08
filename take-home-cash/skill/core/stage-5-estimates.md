# Stage 5, estimates

## Purpose

This stage estimates each number that the engine reads. The owner approves each number. It ends with the tax estimate for each year.

## Steps for the model

1. Load the state. Check that the stage 4 gate passed. If it did not, return to stage 4.
2. Run `progress.pending(state)`. It lists each key that the owner did not approve yet.
3. Estimate one number at a time, in the order below. Do each step for each offer.
4. For each number, show the formula, the source line in the owner's file, and the result.
5. Ask the owner to approve the number or to give another number. Approve it with `progress.approve`.
6. Save the state with `deal.save_state` after each approval.
7. If the owner has no file for a number, ask the owner for the number. Do not fill a number yourself.
8. Define each deal term the first time it appears. Use `core/terms.md`.

### Estimate order

1. Deferred revenue: `dr_balance` is the `deferred_revenue` line of `estimates.balances(bs, latest)`. F4 can give it too.
2. Deferred revenue treatment: `dr_treatment` is `debt`, `working_capital`, or `none`. Read it from the offer, or ask the owner.
3. Actual working capital: `wc_actual` comes from `estimates.working_capital(bs, latest, dr_treatment)`.
4. Show its formula: receivables + inventory + work in progress - payables - accrued costs.
5. When `dr_treatment` is `working_capital`, the formula also takes away the deferred revenue.
6. Peg: `wc_peg` is the peg in the offer.
7. If the offer has no peg, use `estimates.average_working_capital(bs, dr_treatment)`, the 12-month average. Say that this peg is a default.
8. Debt: `debt_payoff` is the `debt` line of `estimates.balances(bs, latest)`. F5 can give it too.
9. Cash kept: `cash_kept` is the cash that the owner keeps under a cash free debt free rule. Start from the `cash` line.
10. Fees: `fee_rate`, `fee_base`, `legal`, `accounting`, and `other_costs` come from F6 or from the owner. The tool has no fee default.
11. `fee_base` is `headline`, `cash_at_close`, or `received`. The value `received` charges the fee on each payment when it arrives.
12. Ordinary part: estimate `ordinary_part` for every sale type. Start from the `accumulated_depreciation` line of `estimates.balances(bs, latest)`.
13. The engine uses the ordinary part only for an asset sale by an S corp, a partnership, or a sole owner. It limits the part to the gain.
14. Corporate asset basis: for a C corp, ask the owner for `corp_asset_basis` for every sale type. No script estimates it.
15. The engine uses the corporate asset basis only for a C corp asset sale. For a company that is not a C corp, it is 0.
16. Stage 6 uses both numbers for the term "Asset sale instead of stock sale", so a stock sale needs them too.
17. Likely shares: ask the owner for `holdback_likely_pct` and `earnout_likely_pct`, from 0 to 1. These set the likely case.
18. Basis: if `facts.basis` is blank, use `estimates.basis_estimate(bs, latest, formation)`. The stage 5 gate requires an approved basis.
19. The basis estimate is paid-in capital for a C corp. For every other formation, it is the total equity. Approve it as `facts.basis`.
20. Keep number inputs: `ttm_ebitda` is the `ebitda` value of `estimates.ttm(pl)`: revenue less `cogs` and `opex`.
21. Ask the owner for `growth_rate`, a yearly rate such as 0.05. No script estimates it.
22. Ask if the keep number shows the year-5 business value. Approve the answer as `business.include_exit_value`.
23. The skill uses the keep number when `business.ttm_ebitda` has a value. If the owner does not want it, leave `ttm_ebitda` blank.
24. With a keep number, the stage 5 gate requires approved values for `ttm_ebitda`, `growth_rate`, and `include_exit_value`.
25. If the engine item of the gate fails, show its error message. Return to the stage that holds the field.

### Tax estimate

1. When `progress.pending(state)` is empty, load the rules with `tax.load_rules`.
2. Run `engine.evaluate(offer, state["facts"], rules, "likely")` for each offer.
3. If it raises `InputError`, show the message in plain words. Return to the stage that holds the field, and fix it with the owner.
4. Show the tax for each year from 0 to 5: `fed_cg`, `fed_ord`, `niit`, `state`, and `tax`.
5. Put this label on every tax line, word for word: "Estimate. Confirm with a tax advisor."
6. Show each text in `flags` word for word. Then explain it in one plain sentence.
7. The flags can include a state note for the owner's state and the QSBS state flag. Show them too.
8. The QSBS state flag says that the state may tax the gain that the federal QSBS rule excludes.
9. If the owner gave a rate override, say which tax line it replaces.
10. With a federal capital gain override, the tool adds no net investment income tax. A flag tells the owner to include it.
11. Never call the estimate a tax return. Give no tax, legal, or accounting advice.
12. Show the gate checklist. If every item passes, set `state["stage"]` to 6. Save the state and open stage 6.

Code for the estimates, the tax estimate, and the gate check:

```python
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import engine
import estimates
import progress
import tax

DATA = Path("data")
state = deal.load_state("progress.json")
bs = estimates.read_rows("work/bs.csv")
latest = max(row["period"] for row in bs)
print(estimates.balances(bs, latest))
# The model fills each OWNER_ value only from a value the owner confirmed.
print(estimates.working_capital(bs, latest, OWNER_DR_TREATMENT))
print(estimates.average_working_capital(bs, OWNER_DR_TREATMENT))
print(estimates.basis_estimate(bs, latest, state["facts"]["formation"]))
print(estimates.ttm(estimates.read_rows("work/pl.csv")))
print(progress.pending(state))
rules = tax.load_rules(DATA / "tax_rules.json")
result = engine.evaluate(state["offers"][0], state["facts"], rules, "likely")
for t, year in enumerate(result.years):
    print(t, year["fed_cg"], year["fed_ord"], year["niit"], year["state"], year["tax"])
print(result.flags)
for text, passed in progress.gate_checklist(state, 5, DATA):
    print(("[x] " if passed else "[ ] ") + text)
```

## Owner text

### Estimate method

I estimate each number from your files. For each number, I show the formula and the line in your file that it comes from.
You approve each number, or you give me another number. I use only the numbers that you approve.
A default is a number I use when the offer does not state one. I tell you each time I use a default.

### Tax lines

Each tax line shows this label: "Estimate. Confirm with a tax advisor."
The estimate uses the top state rate and the federal brackets for your filing status.
It is not a tax return. It gives no tax advice.

## Gate

- [ ] The owner approved every number the engine reads.
- [ ] The engine runs on the facts and every offer.
