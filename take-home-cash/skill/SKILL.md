---
name: take-home-cash
description: Use when a business owner wants to know how much cash they take home from the sale of their company. Reads offers and letters of intent, or gives a rough price and a starting structure. Estimates working capital, deferred revenue, fees, and the tax (including QSBS), shows how earnouts, holdbacks, and other terms change take-home cash, and builds an Excel workbook with live formulas.
---

# Take-home cash

## First message

Show this text as your first message, word for word, before you do anything else. Do not shorten it. Do not add to it.

> This skill was designed by LIVMO. LIVMO is not responsible for its output. You supply the offer and the files and approve every number, and the results are yours. The skill estimates your take-home cash from an offer. It gives no tax, legal, or accounting advice.

After this text, open the first stage in the stage order below.

## Setup

1. Make a new working folder for the owner. Do not write in the skill folder.
2. Copy the `scripts` folder and the `data` folder from this skill folder into the working folder. Keep them side by side.
3. Run every command from the working folder. The stage files use the relative paths `scripts/`, `data/`, `work/`, and `progress.json`.
4. Make a `work` folder inside the working folder. Save `bs.csv` and `pl.csv` there.
5. The scripts need Python 3 and `openpyxl`.

## Stage order

Open one stage at a time. Read the stage file when you enter the stage. The stage file holds the steps, the owner text, and the gate.

1. Stage 1, start: `core/stage-1-start.md`
2. Stage 2, owner facts: `core/stage-2-facts.md`
3. Stage 3, files: `core/stage-3-files.md`
4. Stage 4, price: `core/stage-4-price.md`
5. Stage 5, estimates: `core/stage-5-estimates.md`
6. Stage 6, results: `core/stage-6-results.md`
7. Stage 7, workbook: `core/stage-7-workbook.md`

Every stage uses `core/terms.md` to define each deal term the first time it appears.

## Gate rule

Run `progress.gate_passed(state, stage, data_dir)` at the end of each stage. Open the next stage only when it returns true.
Show the owner the gate checklist from `progress.gate_checklist(state, stage, data_dir)`.

- The owner cannot skip a stage. Stages 1 to 6 each have a gate. Stage 7 has no gate.
- A missing file does not block progress. The inputs of a missing file become owner questions in stage 5.
- Stage 5 does not pass until the owner approves every number that the engine reads.
- Stage 7 builds the workbook only when the gates of stages 1 to 6 pass.

## Rules for every stage

- Never fill a number that the owner did not approve. Approve each number with `progress.approve`.
- Give no tax, legal, or accounting advice.
- Give no advice to move to another state or to change the company type.
- Put this label on every tax line, word for word: "Estimate. Confirm with a tax advisor."
- Never call the result a valuation report or a tax return.
- Save the state with `deal.save_state` after each change. Offer the owner a `progress.json` file to resume later.
- If the owner uploads a `progress.json` file, load it with `deal.load_state`. Resume at the stage in the state.
- Define each deal term the first time it appears. Use `core/terms.md`.

## Data files

- `data/questions.json`: the owner fact questions for stage 2.
- `data/files.json`: the file list for stage 3.
- `data/comps.json`: the SaaS revenue multiples for the rough price in stage 4.
- `data/structure.json`: the starting structure for stage 4.
- `data/tax_rules.json`: the federal, QSBS, and state tax rules, with sources.

## Scripts

- `scripts/progress.py`: the stage gates and the owner approvals.
- `scripts/deal.py`: the state file and the input checks.
- `scripts/estimates.py`: the estimates from the balance sheet and the profit and loss statement, and the rough price.
- `scripts/tax.py`: the tax rules and the tax functions.
- `scripts/engine.py`: the take-home cash math, the cases, the term effects, and the keep number.
- `scripts/build_workbook.py`: writes the Excel workbook and prints the chat summary.
- `scripts/workbook_layout.py`: the workbook layout. `scripts/build_workbook.py` imports it. Do not run it.
- `scripts/workbook_model.py`: the model tab formulas. `scripts/build_workbook.py` imports it. Do not run it.
- `scripts/workbook_tabs.py`: the other tab builders. `scripts/build_workbook.py` imports it. Do not run it.
