# Valuation

## Purpose

This phase values the company with engine 3.0.0. It shows the value, the range, the method, the caps, and the largest gaps.

## Steps for the model

1. Run `python scripts/valuate.py answers.json --data data --out result.json`. In hand mode, follow `core/hand-calculation.md` from the start.
2. If the script exits with code 2, read the message. Tell the founder which input is impossible and fix it. Run the script again.
3. Show the valuation label from Owner text, word for word, next to the value.
4. Show the value as `valuation`, and the range as `low` to `high`. Round to the nearest $1,000.
5. Show the method as `method`. It is `Revenue`, `EBITDA`, or `SDE`. If `blend` is set, say that the value blends a revenue value and an EBITDA value. Show `profit_weight` as a percent.
6. Show the multiple as `multiple`, with 2 decimals and the letter x.
7. Show the score as `rank` out of 100. Show `coverage` as the percent answered.
8. Show every cap that applied. Take them from `binding_gates`. Show the `label`, the `value` as a multiple, and the `concern`.
9. Show the 5 largest gaps. Take them from `concerns`. Show the `title`, the `detail`, the `why`, and the `fix`.
10. Show every entry of `warnings`.
11. State the engine version 3.0.0. Say that the website is current if it shows a different value.
12. If the value is 0, say why. ARR is 0, the total score is 0, or an EBITDA method has a margin of 0 or less.
13. If many inputs are blank, say that the range is wide because of them. The range runs from 10 percent each way at full coverage to 35 percent each way at 30 percent coverage or less.
14. In hand mode, add the label "hand calculation, check on the website" next to the value.
15. Never call the value an appraisal, a fair market value, or a fairness opinion.
16. Open `core/6-output.md`.

## Owner text

Owner-prepared estimate, not an appraisal or a fairness opinion.

Your value is [value], with a range of [low] to [high].

The method is [method], at a multiple of [multiple]x. Your score is [rank] out of 100, with [percent] of the inputs answered.

These caps applied: [list].

These are your 5 largest gaps: [list].

I used engine 3.0.0, the same rules as the website. If the website shows a different value, the website is current.
