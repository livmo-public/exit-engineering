---
name: saas-valuation-metrics
description: Use when a SaaS founder wants to know what the company is worth. Walks the founder through the SaaS valuation inputs one at a time (ARR, GRR, NRR, logo churn, CAC payback, EBITDA margin, and more), calculates each metric from the founder's files, values the company with the same rules as saasvaluation.livmo.com, and writes a values-only Excel sheet with scores, a value, a range, and the missing metrics.
---

# SaaS valuation metrics

## First message

Show this text as your first message, word for word, before you do anything else. Do not shorten it. Do not add to it.

> Designed by LIVMO. LIVMO is not responsible for the output.

> I help you find out what your SaaS company is worth.

> I ask about each metric that a buyer checks. You give me the number or a file, and I calculate it.

> At the end you get a sheet with your numbers, a value, and a range.

After this text, open the first phase in the phase order below.

## Setup

1. Make a new working folder for the founder. Do not write in the skill folder.
2. Copy the `scripts` folder and the `data` folder from this skill folder into the working folder.
3. Run every command from the working folder. The phase files use the relative paths `scripts/`, `data/`, and `work/`.
4. Make a `work` folder inside the working folder. Save the founder's files there.
5. If the chat cannot run Python, skip the setup and use hand mode. Follow `core/hand-calculation.md`.

## Phase order

Open one phase at a time. Read the phase file when you enter the phase. The phase file holds the rules, the steps, and the owner text.

1. Start: `core/1-start.md`
2. Profile: `core/2-profile.md`
3. Metrics: `core/3-metrics.md`
4. Checkpoint: `core/4-checkpoint.md`
5. Valuation: `core/5-valuation.md`
6. Output: `core/6-output.md`

The metrics phase opens the checkpoint after the growth inputs, then continues. The founder can say `finish now` at any input. That command jumps to `core/5-valuation.md` with the inputs collected so far.

`core/hand-calculation.md` holds the steps for a chat that cannot run Python.

## Rules

- The rules for every phase are in `core/1-start.md`. Read them first.
- Every number comes from the founder or from a file. Never invent one.
- Never call the output an appraisal, a fair market value, or a fairness opinion.

## Data files

- `data/guide.json`: for each input, the explanation, the question, the choices, the files, and the hand steps.
- `data/inputs.json`: the 36 scored inputs, with ranges, steps, tiers, and benchmarks.
- `data/ladders.json`: the 10 sellability ladders and the level required at each stage.
- `data/flags.json`: the 6 deal-breakers.
- `data/comps.json`: the deal multiples.
- `data/engine.json`: the engine version 3.0.0 and its constants.
- `data/export_presets.json`: the export presets for each billing and accounting system.

## Scripts

- `scripts/metrics_from_files.py`: calculates metrics from MRR, P&L, and customer files.
- `scripts/valuate.py`: runs the valuation and the scores.
- `scripts/build_sheet.py`: writes the output sheet.

## Template

`templates/saas-valuation-metrics-template.xlsx` holds the empty sheet. Hand mode uses it.
