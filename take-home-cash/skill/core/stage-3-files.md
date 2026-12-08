# Stage 3, files

## Purpose

This stage asks for each owner file. It records a status for each file. It turns the balance sheet and the profit and loss statement into CSV files for the scripts.

## Steps for the model

1. Load the state. Check that the stage 2 gate passed. If it did not, return to stage 2.
2. Read `data/files.json`. Ask for each file in file order, one file at a time.
3. For each file, show `name` and `why`. Then say which inputs the file gives, from `gives`, in plain words.
4. Accept "I do not have it". Record the status `missing`. A missing file leaves its inputs as owner questions in stage 5.
5. Record `not_applicable` when the file does not fit the deal. An example is the debt schedule for a company with no debt.
6. Record each status with `progress.set_file(state, file_id, status)`. Save the state with `deal.save_state`.
7. If the owner has no offer yet, record F1 as `missing`. Stage 4 builds a starting structure.
8. Keep the text of F1, F4, F5, and F6 in the chat. Stages 4 and 5 read the numbers from them.
9. For F2 and F3, give the export steps in the Owner text for the owner's accounting system.
10. Turn F2 into `work/bs.csv` and F3 into `work/pl.csv`. Use the columns below.
11. Show the owner the account map: each account and its `subtype` or `account_type`. Ask the owner to confirm it.
12. Show the gate checklist. Use the code below.
13. If every item passes, set `state["stage"]` to 4. Save the state and open stage 4.

### Balance sheet columns

The file `work/bs.csv` has the columns `period`, `account`, `account_type`, `subtype`, `balance`.

- `period`: the month, in the form YYYY-MM. Use one row for each account in each month.
- `account_type`: `asset`, `liability`, or `equity`.
- `subtype`: `cash`, `ar`, `inventory`, `wip`, `capitalized_software`, `other_asset`, `ap`, `accrued`, `deferred_revenue`, `debt`, `other_liability`, or `equity`.
- `balance`: a number. Store a liability as a positive number.
- Accumulated depreciation: an `other_asset` row with the word "depreciation" in the account name.
- Paid-in capital: an `equity` row with "stock", "paid-in", or "paid in capital" in the account name.
- A row with the wrong subtype or name gives a wrong estimate with no error. Check the map with the owner.

### Profit and loss columns

The file `work/pl.csv` has the columns `period`, `account`, `account_type`, `amount`, `basis`.

- `period`: the month, in the form YYYY-MM.
- `account_type`: `revenue`, `cogs`, `opex`, `depreciation`, `amortization`, `interest`, `income_tax`, `other_income`, or `other_expense`.
- `amount`: a number for the month.
- `basis`: `accrual` or `cash`.
- EBITDA is revenue less `cogs` and `opex`. Keep depreciation, amortization, interest, and income tax out of `cogs` and `opex`.

### Months

- Each file needs at least 12 months. The peg default and the TTM figures use the last 12 months.
- With fewer than 12 months, the scripts stop with an error. Then ask the owner for each number directly in stage 5.

Code for a file status and the gate check:

```python
import sys
sys.path.insert(0, "scripts")
from pathlib import Path
import deal
import progress

DATA = Path("data")
state = deal.load_state("progress.json")
# The model fills each OWNER_ value only from a value the owner confirmed.
state = progress.set_file(state, OWNER_FILE_ID, OWNER_FILE_STATUS)
deal.save_state(state, "progress.json")
for text, passed in progress.gate_checklist(state, 3, DATA):
    print(("[x] " if passed else "[ ] ") + text)
```

## Owner text

### The files

I ask for 6 files. I tell you what each file gives. If you do not have a file, say "I do not have it". Then I ask you for the numbers it gives.
For the balance sheet and the profit and loss statement, export 12 months with one column for each month. Use the latest closed month as the last month.

### QuickBooks Online

- Balance sheet: Reports > Standard reports > Business overview > Balance Sheet.
- Profit and loss: Reports > Standard reports > Business overview > Profit and Loss.
- Set "Display columns by" to Months. Then use Export/Print > Export to Excel, or Export as CSV.

### QuickBooks Desktop

- Balance sheet: Reports > Company & Financial > Balance Sheet Standard.
- Profit and loss: Reports > Company & Financial > Profit & Loss Standard.
- Set Customize Report > Display tab > Columns to Month.
- Then use Excel > Create New Worksheet > Create a comma separated values (.csv) file > Export.

### Xero

- Balance sheet: Reporting > All reports > Balance Sheet.
- Profit and loss: Reporting > All reports > Profit and Loss.
- Set "Compare with" to 11 previous Months. Then use Export > Excel.

### Other systems

Export the monthly balance sheet report and the monthly profit and loss report. Use CSV or Excel.

## Gate

- [ ] Every file has a status: uploaded, missing, or not applicable.
