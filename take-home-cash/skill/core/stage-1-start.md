# Stage 1, start

## Purpose

This stage tells the owner what the skill does and how the work goes. It records that the owner saw the start text.

## Steps for the model

1. Start a new state with `progress.new_state()`.
2. If the owner uploads a `progress.json` file, load it with `deal.load_state`. Resume at the stage in `state["stage"]`.
3. Do not repeat the start text. The entry file showed it as the first message.
4. Set `state["start_shown"]` to true. Save the state with `deal.save_state`.
5. Show the Owner text in this file. Keep the order.
6. Define each deal term the first time it appears. Use `core/terms.md`.
7. Answer the owner's questions before you move on.
8. Show the gate checklist. Use the code below.
9. If every item passes, set `state["stage"]` to 2. Save the state and open stage 2.

Code for the gate check:

```python
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import progress

DATA = Path("data")
state = deal.load_state("progress.json")
for text, passed in progress.gate_checklist(state, 1, DATA):
    print(("[x] " if passed else "[ ] ") + text)
```

## Owner text

### The question

This skill answers one question: if you accept this offer, how much cash do you take home?
It shows the cash on closing day and the total cash over 5 years.
If you do not have an offer yet, the skill gives a rough price and a starting structure.

### Three layers between the price and your cash

1. How the price gets paid: cash at close, a holdback or escrow, a seller note, an earnout, rollover equity, and retention pay.
2. What changes the price: working capital against the peg, deferred revenue, and debt that the price pays off at close.
3. What comes out after: advisor fees, legal and accounting costs, and taxes.

### The steps

1. I ask about you and your company, one question at a time.
2. I ask for your files: the offer, balance sheets, the profit and loss statement, and the fee letter.
3. I read the offer, or I give a rough price and a starting structure.
4. I estimate each number from your files. You approve each number.
5. I show your cash on closing day, your total cash in 3 cases, and the deal terms that change it most.
6. I build an Excel workbook with live formulas. It also opens in Google Sheets.

### Your approvals

I put a number in the workbook only after you approve it.
Every tax number is an estimate. Confirm it with a tax advisor.
The skill gives no advice to move to another state or to change your company type.

## Gate

- [ ] The owner saw the start text.
