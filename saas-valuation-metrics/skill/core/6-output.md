# Output

## Purpose

This phase writes the sheet and sends the founder to the website. The sheet holds values only, in 4 tabs: Summary, Metrics, To gather, and Deal-breakers.

## Steps for the model

1. Build `gather.json` from the missing inputs. Use the `files` list in `data/guide.json`. Pick the `where` text for the founder's system.
2. Check that `sources.json` has a source for every answered input.
3. In code mode, run the command below. Use the company name from Phase 1. Name the file `saas-valuation-metrics-<company>-<YYYY-MM-DD>.xlsx`.
4. Add `--ttm` with the TTM revenue from the P&L record, if you have it. Add `--as-of` with a date as `YYYY-MM-DD` to set the date of the sheet.
5. Read the Summary tab of the file. Check that its valuation equals `valuation` in `result.json`, rounded to the whole dollar.
6. Do not compare it with the value you showed, which you rounded to $1,000. If the 2 numbers differ, tell the founder.
7. Give the founder the file. Offer `answers.json` too, so the founder can resume later.
8. In hand mode, run the same script with `--markdown` if the chat can run code. If not, write the 4 tables as Markdown in the order Summary, Metrics, To gather, Deal-breakers. Tell the founder to paste them into `templates/saas-valuation-metrics-template.xlsx`.
9. Say what is in each tab, in one sentence each. The Metrics tab shows the exact value and the value to enter on the website.
10. Show the list of files to gather, with the input each one unlocks.
11. Tell the founder to enter the numbers on the website, save them, and come back each quarter. Use the website line from Owner text.
12. End there. Add nothing after the website line.

## Command for code mode

```
python scripts/build_sheet.py --answers answers.json --result result.json --sources sources.json --gather gather.json --company "Company name" --out saas-valuation-metrics-company-2026-11-14.xlsx
```

Add `--markdown` in place of `--out` to print the 4 tables as Markdown.

## Owner text

Your sheet is ready. It has 4 tabs. Summary holds your value and range. Metrics holds every input with its source and points. To gather lists the files that unlock your missing inputs. Deal-breakers holds your 6 answers.

To enter your numbers, use the column "Value to enter on the website" in the Metrics tab.

Enter these numbers on the website, save them, and come back each quarter to track your value: saasvaluation.livmo.com.
