# Metrics

## Purpose

This phase walks the founder through the inputs one at a time. Each input follows the same loop. The founder can leave at any point with `finish now`.

## Commands

The founder can say these words at any input:

- `skip`: mark the input as missing and move on.
- `finish now`: stop the loop and open `core/5-valuation.md` with the inputs collected so far.

## Records

Keep these three records. Save them after each confirmed input.

- `answers.json`: `{"profile": {...}, "values": {"grr": 92}, "flags": {"litigation": "yes"}, "addbacks": [{"label": "...", "amount": 12000, "reason": "..."}]}`
- `sources.json`: `{"grr": {"source": "calculated from a file", "detail": "Stripe subscriptions export"}}`. The `source` is `told`, `calculated from a file`, or `estimate`.
- `gather.json`: a list of `{"key": "grr", "file": "<file label>", "where": "<where text>", "unlocks": ["nrr", "logoChurn"]}`. Add one row for each missing input.

Also keep a list of the files in hand and a list of the files already asked for.

## Steps for the model

1. Read `data/guide.json`. Walk the `inputs` in the order given. It is the order of the website form and of the sheet.
2. Skip the 4 profile keys. Phase 2 collected them.
3. For each input, run the loop below. The `section` field names the form section: `company`, `growth`, `profit`, `operations`, `product`, or `flags`.
4. After the last input with the section `growth`, open `core/4-checkpoint.md`. Then return here and continue with `profit`.
5. When the last input is done, open `core/5-valuation.md`.
6. If the founder says `finish now`, stop. Open `core/5-valuation.md`. Do not ask for the other inputs.

## The loop for one input

1. Explain. Show the `explain` sentences of the input. Add the benchmark in one sentence, so the total stays at 3 sentences or less. A deal-breaker has no benchmark. Read the benchmark from `data/inputs.json` at the founder's stage. A number input uses `bm`, and the stage picks the value. A slider uses the top tier, in `tiers` or in `tiers_by_profile`. A ladder uses `required`, and the stage picks the level.
2. Ask. For a question input, ask the `question` and show the `choices`. The founder picks one. Record its `value`, record the source as `told`, and go to step 8. A question input is a select, a ladder, or a deal-breaker.
3. For a number input, ask: "Do you know this number?"
4. If the founder knows it, record the number and ask where it comes from. For example, Stripe, the P&L, or an estimate. Go to step 7.
5. If the founder does not know it, name the file that calculates it. Read the file ids in `files` and the matching entries in `files` at the end of `data/guide.json`. Show the `label` and the `where` text for the founder's system.
6. Ask for the file once, at the first input that needs it. Keep the file in hand and reuse it for every other input that it unlocks. Never ask for the same file twice. If the founder has no file, mark the input as missing, add a row to `gather.json`, and move on. If the founder can give the raw numbers, use the `hand_steps` of the input.
7. Calculate. In code mode, run the script from the commands below and read the record for the input. In hand mode, follow the `hand_steps` and `core/hand-calculation.md`. Show the formula string of the record. Ask the founder: "Is this right?" Record the number only after the founder confirms.
8. Record the source in `sources.json`. Save the value in `answers.json`.
9. Show the points. In code mode, run `valuate.py` on `answers.json` and read the entry for the input in `inputs`. It holds `points`, `max_points`, and `tier_label`. In hand mode, use the points steps in `core/hand-calculation.md`. Say "X points out of Y". Then name the benchmark that you stated in step 1. The `benchmark` field is null for every input except the 3 number inputs.

## Commands for code mode

Run this when a new file arrives. Pass every file in hand. The script reads them together.

```
python scripts/metrics_from_files.py --mrr work/mrr.csv --mrr-preset stripe --pnl work/pnl.csv --pnl-preset qbo --customers work/customers.csv --addbacks addbacks.json --fte 12 --out metrics.json
```

- Leave out the options for files you do not have.
- `--preset` is `stripe`, `qbo`, `qbd`, `xero`, or `generic`. It sets the system of every file. The default is `generic`.
- If the files come from 2 systems, set the system of each file. Use `--mrr-preset`, `--pnl-preset`, and `--customers-preset`.
- For example, a Stripe export and a QuickBooks Online P&L use `--mrr-preset stripe --pnl-preset qbo`.
- Stripe has no P&L export. Xero has no MRR export. Only `generic` has a customer list, and the script uses it by default.
- `--category-map` takes a JSON file. It maps a lowercase P&L account name to a category. Ask the founder for the category of each account. The categories are `revenue_recurring`, `revenue_other`, `cogs`, `sm`, `rd`, `ga`, and `other`.
- `--columns` maps the header names of the MRR file and the customer list. One map applies to both files.
- If a Stripe export has no `Customer Name` column, map `customer` to `Customer Email`. Give the customer list the same header.
- `--as-of` takes a month as `YYYY-MM`. ARR is measured at the end of the last full month.
- The last month of an MRR file can be partial, as in a Stripe export. Then pass the last full month with `--as-of`.
- `metrics.json` holds one record per metric: `value`, `formula`, `inputs`, and `reason`. A `value` of null means the script cannot calculate it. Tell the founder the `reason` in plain words.
- The script always lists `newCacRatio`, `ltvCacRatio`, and `cacPaybackPeriod`. They need both the MRR file and the P&L.
- If an upstream input is missing, the `value` is null and the `reason` names the input. Ask the founder for the number, or mark the input as missing.

Run this after each confirmed input, and at the end:

```
python scripts/valuate.py answers.json --data data --out result.json
```

- Exit code 2 means an input is impossible. Read the message, tell the founder, and fix that input.
- Show the `warnings` in the result. They say when the website would clamp or round a value.

## File errors

The script stops with an error when a file has the wrong shape. Tell the founder in plain words and ask for a new file.

- A billing lump: the file shows invoices in place of MRR. Ask for MRR by customer by month, with annual plans spread over 12 months.
- A missing month: the file has no rows for a month. Ask for a new export with every month in the range.
- An `as_of` month outside the file: ask the founder for a month inside the range.
- Fewer than 13 months: GRR, NRR, growth, and churn need 13 months. The 3-year CAGR needs 37 months. Mark those inputs as missing and say why.

## Special inputs

- ARR: Phase 2 collected it. Use the ARR in `profile`. Never replace it with run rate.
- ARR from a QuickBooks or Xero file: the file must hold recurring subscription lines only. Ask the founder to confirm that it has no setup fees, services, or one-time sales. Do not record ARR before the founder confirms.
- Customer concentration: the record gives an option number from 1 to 4. Record that number.
- EBITDA margin: this is adjusted EBITDA. The founder adds back personal costs and one-time costs. The founder does not add back the owner's salary, unless an operator already does the owner's job.
- Add-backs: ask the founder for each add-back with a label, an amount, and a reason. Never fill an amount yourself. Save them in `addbacks.json` and in `answers.json`.
- Reported and adjusted EBITDA: show both. Save the reported margin in `values.ebitdaMarginReported`.
- TTM revenue: the P&L record `ttmRevenue` checks ARR. If ARR is more than 25 percent above TTM revenue, tell the founder that a buyer will ask to reconcile.
- Rule of 40: do not ask. The engine adds growth and EBITDA margin. Show the sum and the points when both are answered. If not, mark it as missing.
- Years profitable: each year needs 12 months of P&L. If the formula says "at least", the P&L ends before a year with a loss.
- Then tell the founder that the count is a minimum. Ask for the annual P&L to count the earlier years. Without it, record the minimum.
- ARR per employee: ask for the headcount in full-time equivalents. Pass it with `--fte`.
- Percent inputs: the website limits each input to a range and rounds it to a step. Record the exact value. The script applies the website rules.

## Owner text

Here is the input. I explain it, and then I ask what you know.

Do you know this number?

If you do not know it, I ask for the file that calculates it. I ask for each file once.

Is this right?

Say `skip` to leave an input out. Say `finish now` to see your value with what you gave me.
