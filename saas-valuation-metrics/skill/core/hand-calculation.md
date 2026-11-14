# Hand calculation

## Purpose

Use this file when the chat cannot run Python. It gives the steps for single metrics, for the points, and for the valuation. The tables are in `data/`.

## Steps for the model

### Single metrics

1. Use the `hand_steps` of the input in `data/guide.json`. Each metric is a simple ratio.
2. Match customer names after you trim spaces, ignore case, and collapse double spaces. "Acme Inc" and "ACME INC " are one customer.
3. Use MRR, not invoices or cash receipts. An annual invoice puts the full amount in one month and 0 in the other 11. Ask for MRR.
4. Do not guess a metric when the file has too few months. GRR, NRR, growth, and churn need 13 months. The 3-year CAGR needs 37 months.
5. Show every formula with the numbers filled in. Ask the founder to confirm.
6. Round each value to the step in `data/inputs.json` and clamp it to the minimum and maximum. Round ARR to the nearest $100,000, with a maximum of $50,000,000.

### Stage

1. Read `stage_bounds` in `data/engine.json`: 500000, 2000000, 5000000, and 20000000.
2. The stage is 1 plus the number of bounds that ARR meets or exceeds.

### Points for one input

Read the input in `data/inputs.json`. Use its `kind`.

1. Slider or calculated: pick the tier list. Use `tiers`. If it is null, use `tiers_by_profile` with the key `acv|gtm|pricing`. If acv is not `<5K`, use `5-10K` in the key.
2. Sort the tiers by points, highest first. If tier values rise with points, take the first tier with a value at or below the founder's value.
3. If tier values fall as points rise, take the first tier with a value at or above the founder's value. If no tier fits, take the lowest tier.
4. Select: the points are those of the tier whose `value` equals the option number. A blank or 0 means not answered.
5. Number (`cagr3y`, `logoChurn`, `contractCoverage`): read `bm` and take the value at position stage minus 1. If it is 0, the input does not apply at this stage.
6. If `higher_better` is true, give 4 points at or above `bm`. Give 3 at 75 percent of `bm`, 2 at 50 percent, and 1 above 0. Give 0 otherwise.
7. If `higher_better` is false, give 4 points at or below `bm`. Give 3 at 1.5 times `bm`, 2 at 2 times, and 1 at 3 times. Give 0 above that.
8. Ladder: read `required` in `data/ladders.json` at position stage minus 1. If it is 0, the input does not apply. Otherwise points equal 4 times the chosen level, divided by `required`, rounded down, with a maximum of 4.
9. Years profitable counts as 0 when the EBITDA margin is 0 or less. It is not answered when the margin is blank and the input is blank.
10. Rule of 40 equals ARR growth plus EBITDA margin. It is answered only when both are answered.

### Rank and coverage

1. For each applicable input, the maximum points are the highest `points` in its tier list. A ladder and a number input have a maximum of 4.
2. Multiply points by `weight` for each answered input. Add them. The sum is the total.
3. Multiply maximum points by `weight` for every applicable input. Add them. The sum is the maximum total.
4. Rank is the total divided by the maximum total, times 100, rounded to a whole number. Halves round up.
5. Coverage is the weight of the answered inputs divided by the weight of the applicable inputs.

### Valuation

1. Find the method. If `ownerDependence` is answered at level 0 or 1, use SDE. If the SDE base is 0 or less, use Revenue.
2. Otherwise read the EBITDA margin. Profit weight is 0 when the margin is blank or 0 or less. Otherwise it is the margin divided by 25, with a maximum of 1.
3. Profit weight 0 gives Revenue. Profit weight 1 gives EBITDA. A value between gives a blend of both.
4. The base is ARR for Revenue. For EBITDA and SDE, the base is ARR times the margin.
5. Pick the row in `data/comps.json` where ARR is at or above `min_revenue` and below `max_revenue`, with the method. If SDE has no row, use the EBITDA row. For ARR at or above the last maximum, use the last bracket.
6. Floor equals half of `p25`.
7. Top multiple: for Revenue and for SDE, it is `p75`. The EBITDA ceiling does not apply to SDE. For EBITDA, and for both parts of a blend, it is the ceiling. Ceiling equals `median` times (`p75` divided by `median`) to the power of (percentile minus 50) divided by 25. Read the percentile in `ebitda_ceiling_percentile` in `data/engine.json`, at position stage minus 1.
8. Find the multiple at rank r from 0 to 100. For r up to 25, go from floor to `p25` by r divided by 25. For r up to 50, go from `p25` to `median`. For r up to 75, go from `median` to the top multiple. Above 75, use the top multiple.
9. A move from a to b by fraction t equals a times (b divided by a) to the power t.
10. Apply the GRR gate to the multiple. Below 70, for Revenue use the lower of 1 and `p25`. For EBITDA or SDE use the lower of 4 and `p25`. From 70 to 79: for Revenue use `median`, and for the others `p25`. From 80 to 89: for Revenue use the square root of `median` times `p75`, and for the others `median`. At 90 or more, or blank, no gate applies.
11. Apply each deal-breaker answered "no" that applies at the stage, from `data/flags.json`. Cap `p25` means `p25`. Cap `median` means `median`. Cap `under70` means the lower of the fixed value in `fixed_under_70_cap` and `p25`.
12. The multiple is the lowest of the interpolated multiple and every cap.
13. The valuation is the base times the multiple. It is 0 when ARR is 0, the total is 0, or the base is 0 or less.
14. For a blend, compute the Revenue valuation and the EBITDA valuation, both with the ceiling. The valuation is (1 minus profit weight) times the first, plus profit weight times the second.
15. Range half width equals 0.10 plus 0.25 times the lower of 1 and (1 minus coverage) divided by 0.70. The range is the valuation times (1 minus half width) to times (1 plus half width).
16. Label the result "hand calculation, check on the website".

### Sheet

1. Write the 4 tables as Markdown in this order: Summary, Metrics, To gather, Deal-breakers.
2. Use these Metrics columns: Input, Exact value, Value to enter on the website, Source, Points, Max points, Weight, Benchmark, Status.
3. Put the 4 profile fields first in the Metrics rows. Then put the inputs in the order of `form_order` in `data/inputs.json`.
4. Put the reported EBITDA margin right after the EBITDA margin. Put the add-backs last.
5. In the website column, write a select as its number and label, such as `3: Clear Differentiation`.
6. Write a ladder as its level and the level text. Write a profile answer as its label, such as `Sales-led`.
7. Use these To gather columns: Input, File, Where to find it, Unlocks.
8. Use these Deal-breakers columns: Deal-breaker, Your answer, Cap if "no", Why buyers care.

## Owner text

I cannot run code in this chat, so I calculate by hand from the steps and tables. I label the result "hand calculation, check on the website".
