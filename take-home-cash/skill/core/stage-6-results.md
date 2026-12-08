# Stage 6, results

## Purpose

This stage shows the cash on closing day and the total cash in 3 cases. It also shows the top term effects and the keep number.

## Steps for the model

1. Load the state. Check that the stage 5 gate passed. If it did not, return to stage 5.
2. Load the rules with `tax.load_rules`. Run `engine.cases(offer, state["facts"], rules)` for each offer.
3. Put the label "Estimate. Confirm with a tax advisor." on every line that holds tax or a number after tax.
4. Define each deal term the first time it appears. Use `core/terms.md`.

### Closing cash

1. Show the closing cash of each offer: `closing_cash` of the likely result.
2. Show the year 0 lines from `years[0]` as a list: `gross`, `adj`, `fees`, `corp_tax`, `tax`, and `cash`.
3. Name each part of the price that pays later: holdback, earnout, seller note, and retention pay.
4. Show `rollover_value` and `cash_kept` on their own lines. They are not in the closing cash or the total cash.

### Cases

1. Show `total_cash` for the worst, likely, and best cases of each offer.
2. Say what each case uses. Worst: no holdback release, no earnout, and no retention pay.
3. Likely: the owner's holdback and earnout shares, and the full retention pay. Best: all of each.
4. The seller note pays in every case. If `note_after_bank` is true, show the flag about the bank loan.
5. If the state has more than 1 offer, show the offers side by side.

### Flags

1. Show each text in `flags` of the likely result word for word. Then explain it in one plain sentence.
2. The flags can include a state note for the owner's state and the QSBS state flag. Show them with the cases.

### Term effects

1. Run `engine.term_effects(offer, state["facts"], rules)` for the first offer.
2. Show the top 3 effects: `label`, `closing_delta`, and `total_delta`.
3. Say that each effect is the change in likely cash when only that one term changes.
4. Show each effect as a fact about the math. Do not advise the owner to ask the buyer for a term.

### Keep number

1. The skill uses the keep number only when `business.ttm_ebitda` has a value, as `progress.keep_used(state)` shows.
2. If it is false, say that the keep number needs a TTM EBITDA value. Skip to the gate.
3. Run `engine.keep_number(state["business"], offer, state["facts"], rules)` for the first offer.
4. Show `profit_after_tax` for years 1 to 5 and the `total`.
5. If `exit_value_after_tax` has a value, show it on its own line, as the optional year-5 business value.
6. Show the likely total cash of the first offer next to the keep number.

### Gate check

1. Set `state["results_shown"]` to true only after the owner sees all the parts above. Save the state with `deal.save_state`.
2. Show the gate checklist. If every item passes, set `state["stage"]` to 7. Save the state and open stage 7.

Code for the results:

```python
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import engine
import progress
import tax

DATA = Path("data")
state = deal.load_state("progress.json")
rules = tax.load_rules(DATA / "tax_rules.json")
facts, offer = state["facts"], state["offers"][0]
results = engine.cases(offer, facts, rules)
print(results["likely"].closing_cash, {k: r.total_cash for k, r in results.items()})
for effect in engine.term_effects(offer, facts, rules)[:3]:
    print(effect.label, effect.closing_delta, effect.total_delta)
print(results["likely"].flags)
if progress.keep_used(state):
    print(engine.keep_number(state["business"], offer, facts, rules))
```

Code for the gate check. Run it only after the owner saw the results:

```python
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import progress

DATA = Path("data")
state = deal.load_state("progress.json")
state = {**state, "results_shown": True}
deal.save_state(state, "progress.json")
for text, passed in progress.gate_checklist(state, 6, DATA):
    print(("[x] " if passed else "[ ] ") + text)
```

## Owner text

### Your cash on closing day

This is the cash you get on closing day, after price changes, fees, and the tax on the year 0 payments.

### Your total cash in 3 cases

- Worst case: the holdback, the earnout, and the retention pay do not pay.
- Likely case: they pay at the shares that you gave.
- Best case: they all pay in full.

### Term effects on your cash

Each line shows the change in your cash when one deal term changes and the rest stay the same.

### Keep number

The keep number is your after-tax profit for 5 years if you keep the business. The optional line adds the business value in year 5, after tax.
Compare it to the total cash from the sale.

## Gate

- [ ] The owner saw the results.
