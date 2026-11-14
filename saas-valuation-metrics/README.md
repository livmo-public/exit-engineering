# SaaS Valuation Metrics

Designed by LIVMO. LIVMO is not responsible for the output. You supply every number, and the results are yours. The output is an owner-prepared estimate, not an appraisal or a fairness opinion.

This tool helps a SaaS founder calculate the inputs of the [saasvaluation.livmo.com](https://saasvaluation.livmo.com) valuation from the founder's own exports. The founder gives MRR by customer, a P&L, and a customer list. A script calculates ARR and 17 of the 36 inputs from those files. The founder answers the rest.

The tool then values the company with the website's engine, version 3.0.0. It writes a sheet that shows each number, its source, and its points. The founder enters the numbers on the website to save them.

Status: untested. We are looking for feedback.

Last updated: November 14, 2026.

## Files

| File | What it is |
|---|---|
| [saas-valuation-metrics-guidebook.pdf](guidebook/saas-valuation-metrics-guidebook.pdf) | The guidebook. It explains how a buyer values a SaaS company and defines each of the 36 inputs. |
| [saas-valuation-metrics-sop.md](sop/saas-valuation-metrics-sop.md) | The procedure. It has 5 phases, from file gathering to a quarterly repeat. |
| [saas-valuation-metrics-skill.zip](dist/saas-valuation-metrics-skill.zip) | The skill package for Claude.ai and Claude Code. It holds the empty sheet template. |
| [saas-valuation-metrics-template.xlsx](templates/saas-valuation-metrics-template.xlsx) | The empty sheet, for a founder who calculates by hand. |
| [gpt-instructions.md](skill/gpt-instructions.md) | The instructions for a ChatGPT custom GPT. |
| [any-ai-prompt.md](skill/any-ai-prompt.md) | One prompt for any AI chat. |
| [sample-saas-valuation-metrics.xlsx](examples/sample-saas-co/sample-saas-valuation-metrics.xlsx) | A sample sheet for the synthetic company "Sample SaaS Co." |

The guidebook is also available as [HTML](guidebook/saas-valuation-metrics-guidebook.html).

## Installation

### Claude.ai

1. Download `dist/saas-valuation-metrics-skill.zip` from the repository.
2. Open Settings in Claude.ai. Find the Skills section and upload the zip file.
3. Switch the skill on.
4. Start a new chat and write: "Help me calculate my SaaS metrics for a valuation."

### Claude Code

1. Download `dist/saas-valuation-metrics-skill.zip` from the repository and unzip it. The archive holds one folder named `saas-valuation-metrics`.
2. Copy that folder into `~/.claude/skills/`. The result is `~/.claude/skills/saas-valuation-metrics/SKILL.md`.
3. Start Claude Code and write: "Help me calculate my SaaS metrics for a valuation."

Use the zip file in place of the `skill/` folder. The zip holds the template at `templates/saas-valuation-metrics-template.xlsx`, which the skill text names.

### ChatGPT custom GPT

1. In ChatGPT, create a new GPT.
2. Open `skill/gpt-instructions.md` in the repository. Paste its full text into the Instructions field.
3. Upload the files from the `core`, `data`, and `scripts` folders inside the `skill` folder. The instructions file lists each one.
4. Turn on Code Interpreter. The GPT needs it to run the scripts and to build the sheet.
5. Save the GPT, start a chat, and write: "Help me calculate my SaaS metrics for a valuation."

### Any AI chat

1. Open `skill/any-ai-prompt.md` in the repository.
2. Paste its full text into a new chat.
3. Follow the steps in the chat.

## Sample company

The folder `examples/sample-saas-co/` holds a synthetic company, "Sample SaaS Co." Every name and figure is invented. The company has 102 active customers and 12 employees. It sells subscriptions with a sales-led motion.

The sample files are:

- `mrr-by-customer.csv`, 37 months of MRR by customer
- `pnl.csv`, 36 months of profit and loss
- `customers.csv`, the contract term of each customer
- `addbacks.json`, 2 add-backs with a reason for each
- `answers-questions.json`, the founder answers that no file can calculate
- `sample-saas-valuation-metrics.xlsx`, the finished sheet

The sample gives these results:

| Item | Value |
|---|---|
| ARR | $3,430,044 |
| Trailing 12-month revenue | $3,169,732 |
| Gross revenue retention | 87.5% |
| Net revenue retention | 95.5% |
| Adjusted EBITDA margin | -1.5% |
| Method | Revenue |
| Valuation | $9,837,229 |
| Range | $8,853,506 to $10,820,952 |
| Cap that applied | Gross revenue retention 80 to 89% |

The guidebook uses this company in every worked example.

To rebuild the sample files and the sheet, run this command from the `saas-valuation-metrics/` folder:

```
python tools/make_sample.py examples/sample-saas-co
```

The scripts need Python 3 and the `openpyxl` package. A rebuild gives the same files each time.

## Drift check

The engine copy follows calculator commit `afb696d`. A maintainer checks for a calculator change with this command, from the `saas-valuation-metrics/` folder:

```
bash tools/export_engine.sh --check --commit origin/main
```

The script reads the calculator checkout in `SVC_REPO` and never writes to it. It does not fetch, so run `git fetch` in the checkout first.

- Exit code 0 means no drift.
- Exit code 1 prints the differences. A difference in the `source_commit` line alone means that the rules did not change.
- If other lines differ, review the change before you adopt it.

To adopt a new commit, set `COMMIT` in `tools/export_engine.sh` and the pinned commit in `tests/test_engine_data.py`. Then run the export without `--check`. Rebuild the sample, the template, and the zip, and run the tests.

## Test status and feedback

This tool is untested in real use. The only test so far is a scripted run of the scripts on a synthetic company. We are looking for feedback.

These items are untested:

1. Real exports from Stripe, QuickBooks Online, QuickBooks Desktop, and Xero. The column layouts are not confirmed against real files.
2. A full session in Claude.ai, in a ChatGPT custom GPT, or in another AI chat.
3. The Claude.ai Skills upload location in each plan.

Compare the value in the sheet with the value on the website. If they differ, the website is current.

To send feedback, open an issue at https://github.com/livmo-public/exit-engineering/issues. Tell us the AI you used, the files you gave it, and what went wrong.

## Next step

Book a 30-minute exit assessment: https://calendly.com/khaledazar/exit-builder

## License

The guidebook (PDF and HTML) and the procedure are licensed under CC BY-NC-ND 4.0. The skill in `skill/`, the tools in `tools/`, the tests in `tests/`, and the templates in `templates/` are licensed under the MIT License. See `skill/LICENSE`, `tools/LICENSE`, and the root `LICENSE`.
