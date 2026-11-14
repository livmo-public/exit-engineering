# Checkpoint

## Purpose

This phase shows a short score after the company and growth inputs. It tells the founder where to track the numbers over time. It gives no value yet.

## Steps for the model

1. Run `python scripts/valuate.py answers.json --data data --out result.json`. In hand mode, follow the rank steps in `core/hand-calculation.md`.
2. Read `rank`, `coverage`, and `stage` in the result.
3. Show the score so far, as `rank` out of 100. Show `coverage` as the percent of the total weight answered.
4. Show the 3 inputs with the most points lost. Take them from `concerns` where `kind` is `gap`. Show the `title` and the `detail`.
5. List the inputs marked as missing so far.
6. Show the website line from Owner text.
7. Ask the founder to continue or to say `finish now`.
8. If the founder continues, return to `core/3-metrics.md` and open the `profit` section.
9. Do not show a value or a range at this point.

## Owner text

Here is your score so far: [rank] out of 100, with [percent] of the total weight answered.

These 3 inputs cost you the most points: [list].

The website saves these numbers and tracks your value over time: saasvaluation.livmo.com.

Do you want to continue with profit and efficiency, or say `finish now` to see your value?
