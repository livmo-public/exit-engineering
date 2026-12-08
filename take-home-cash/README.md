# Take-Home Cash

A skill for Claude and ChatGPT answers one question for a business owner. The question is: "If I accept this offer, how much cash do I take home, on closing day and in total?"

Status: untested. We are looking for feedback.

The skill asks for your company type, your state, and your tax facts. It reads your offer, your balance sheets, and your P&L. You approve every number. It then builds an Excel workbook with live formulas.

The workbook shows these results:

- your cash on closing day
- your total cash in a worst, likely, and best case
- the effect of each deal term on your cash
- the after-tax profit if you keep the business

Three layers sit between the price and your cash:

1. How the price gets paid: cash at close, holdback or escrow, seller note, earnout, rollover equity, and retention or transition pay.
2. What adjusts the price: working capital against the peg, deferred revenue, and debt paid off at closing.
3. What comes out after: advisor fees, legal and accounting costs, and taxes.

If you have no offer yet, the skill gives a rough price and a starting structure.

Last updated: December 8, 2026.

## Start text

The skill instructions tell the model to show this text first, word for word.

> This skill was designed by LIVMO. LIVMO is not responsible for its output. You supply the offer and the files and approve every number, and the results are yours. The skill estimates your take-home cash from an offer. It gives no tax, legal, or accounting advice.

## Files

| File | What it is |
|---|---|
| [take-home-cash-skill.zip](dist/take-home-cash-skill.zip) | The skill package for Claude.ai and Claude Code. |
| [take-home-cash-gpt-scripts.zip](dist/take-home-cash-gpt-scripts.zip) | The 9 scripts for the ChatGPT custom GPT, in one archive. |
| [gpt-instructions.md](skill/gpt-instructions.md) | The instructions to paste into a custom GPT. |
| [take-home-cash-workbook.xlsx](examples/sample-co/take-home-cash-workbook.xlsx) | A sample workbook built from the synthetic company "Sample Co." |
| [offer.md](examples/sample-co/offer.md) | The sample offer, written as a short letter of intent. |

## Install

### Claude.ai

1. Download `dist/take-home-cash-skill.zip` from the repository.
2. Open Settings in Claude.ai. Find the Skills section and upload the zip file.
3. Switch the Take-Home Cash skill on.
4. Start a new chat and write: "How much cash do I take home from this offer?" The skill instructions tell the model to show the start text first.

### Claude Code

1. Download `dist/take-home-cash-skill.zip` from the repository and unzip it. The archive holds one folder named `take-home-cash`.
2. Copy that folder into `~/.claude/skills/`. The result is `~/.claude/skills/take-home-cash/SKILL.md`.
3. Install the `openpyxl` package with `pip install openpyxl`. The scripts need it to build the workbook.
4. Start Claude Code and write: "How much cash do I take home from this offer?" The skill instructions tell the model to show the start text first.

### ChatGPT custom GPT

1. In ChatGPT, create a new GPT.
2. Open `skill/gpt-instructions.md` in the repository. Paste its full text into the Instructions field.
3. Upload the 14 knowledge files in the table below. A custom GPT takes at most 20 files. The table includes `take-home-cash-gpt-scripts.zip`. Do not unzip it. The setup code in the instructions unzips it.
4. Turn on Code Interpreter. The GPT needs it to run the scripts and to build the Excel workbook.
5. Save the GPT, start a chat, and write: "How much cash do I take home from this offer?" The GPT instructions tell the model to show the start text first.

| Knowledge file | Where it comes from |
|---|---|
| `stage-1-start.md` | The `skill/core` folder |
| `stage-2-facts.md` | The `skill/core` folder |
| `stage-3-files.md` | The `skill/core` folder |
| `stage-4-price.md` | The `skill/core` folder |
| `stage-5-estimates.md` | The `skill/core` folder |
| `stage-6-results.md` | The `skill/core` folder |
| `stage-7-workbook.md` | The `skill/core` folder |
| `terms.md` | The `skill/core` folder |
| `questions.json` | The `skill/data` folder |
| `files.json` | The `skill/data` folder |
| `comps.json` | The `skill/data` folder |
| `structure.json` | The `skill/data` folder |
| `tax_rules.json` | The `skill/data` folder |
| `take-home-cash-gpt-scripts.zip` | The `dist` folder |

## Sample company

The folder `examples/sample-co/` holds a synthetic company, "Sample Co." Every name and figure is invented. The folder has 13 months of balance sheets, 12 months of P&L, a letter of intent, the finished workbook, and `progress.json`. In `progress.json`, the owner has approved every number.

Sample Co. is an S corporation with a stock sale offer. The owner files jointly and has $800,000 of other income. The sample uses a 5% state rate to match this example.

A $5,000,000 offer with $3,500,000 cash at close, a $500,000 holdback, and a $1,000,000 earnout:

| Step | Amount |
|---|---|
| Headline price | $5,000,000 |
| Holdback, paid later if no claims | -$500,000 |
| Earnout, paid later if targets are met | -$1,000,000 |
| Deferred revenue deducted from the price | -$200,000 |
| Working capital below the peg | -$100,000 |
| Fees and deal costs | -$300,000 |
| Tax estimate | -$600,000 |
| Cash on closing day | $2,300,000 |

The tax depends on where you live, your company type (for example, a C corporation or an S corporation), and the deal structure. A C corporation owner who qualifies for the QSBS exclusion can pay no federal tax on part or all of the gain. Confirm every tax number with a tax advisor.

The tool supports owners outside the US only with 3 override rates. It cannot estimate a non-US C corp asset sale.

To rebuild the sample files and the workbook, run this command from `take-home-cash/`:

```
python tools/make_sample.py examples/sample-co
```

The scripts need Python 3 and the `openpyxl` package.

## Before you rely on it

Do these checks first. The skill is new, and these items are not yet confirmed.

1. Run the skill on a real offer. Only the sample offer has been tested.
2. Run one full live session in Claude.ai and in ChatGPT. No live session has been done yet.
3. Open the sample workbook in Google Sheets. Confirm that the figures calculate and that no cell shows an error.
4. Confirm every tax number with a tax advisor. The tax rules are estimates.

To send feedback, open an issue at https://github.com/livmo-public/exit-engineering/issues.

## Next step

Book a 30-minute exit assessment: https://calendly.com/khaledazar/exit-builder

## License

The skill in `skill/`, the tools in `tools/`, the tests, the sample files, and the sample workbook (.xlsx) are licensed under the MIT License. See `skill/LICENSE`, `tools/LICENSE`, and the root `LICENSE`.
