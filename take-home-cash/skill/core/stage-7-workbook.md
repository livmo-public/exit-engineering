# Stage 7, workbook

## Purpose

This stage builds the Excel workbook, gives it to the owner, and shows the chat summary and the next step.

## Steps for the model

1. Load the state. Run `progress.gate_passed(state, stage, data_dir)` for stages 1 to 6.
2. If a stage fails, return to that stage. Do not build the workbook.
3. Set `state["stage"]` to 7. Save the state with `deal.save_state`.
4. Run `python scripts/build_workbook.py --state progress.json --data data --out take-home-cash-workbook.xlsx`.
5. If the command stops with exit code 2, it prints "Input error:" and the cause.
6. Tell the owner the cause in plain words. Name the stage that fixes it, and return to that stage. Do not retry in a loop.
7. The command prints the chat summary as JSON. Give the owner the xlsx file first.
8. Then show the summary in plain words. Put the label "Estimate. Confirm with a tax advisor." on each number after tax.

### Summary keys

- `closing_cash`: the cash on closing day for the first offer, in the likely case.
- `cases`: for each offer, the total cash in the `worst`, `likely`, and `best` cases.
- `top_terms`: the 3 deal terms that change the likely total cash most, with `closing_delta` and `total_delta`.
- `keep`: the keep number, with `profit_after_tax`, `total`, and `exit_value_after_tax`. A null value means the keep number is not used.
- `flags`: the notes from the engine. Show each one word for word, then explain it in one plain sentence.
- `next_step`: show this text word for word.

### Closing

1. If `business.is_saas` is true, show the closing line from the Owner text.
2. Offer a final `progress.json` file, so the owner can resume later.
3. Never call the workbook a valuation report or a tax return. Give no tax, legal, or accounting advice.
4. If the owner changes a number, approve it, return to the stage of that number, and build the workbook again.

Code for the last gate check and the build:

```python
import subprocess
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import progress

DATA = Path("data")
state = deal.load_state("progress.json")
ready = all(progress.gate_passed(state, stage, DATA) for stage in range(1, 7))
if ready:
    run = subprocess.run([sys.executable, "scripts/build_workbook.py", "--state", "progress.json",
                          "--data", "data", "--out", "take-home-cash-workbook.xlsx"],
                         capture_output=True, text=True)
    print(run.returncode, run.stdout, run.stderr)
```

## Owner text

### Your workbook

The workbook opens in Excel. To use Google Sheets, upload the file to Google Drive and open it with Google Sheets.
Every result is a live formula. Change an input, and every result follows.
The tabs are Start, Owner facts, Inputs, Tax rules, Model, Waterfall, Cases, Timeline, What changes the cash, Compare, Keep, Terms, and Sources.

### Closing line

For a full valuation of a SaaS business, go to saasvaluation.livmo.com.
