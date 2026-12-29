# Changes

## 0.1.0, on GitHub, not on PyPI yet

The first version. Names can still change until version 1.0.

Corrected since it became public on 29 December 2026:

- The p-value beside a `"mean ratio (ci)"` was the one of the plain values, so it could disagree
  with the interval. It now tests the logarithms, as the interval does. A table that shows a
  geometric mean and no mean does the same.
- `cumulative_incidence`: the standard error was wrong by up to 0.0017 if two kinds of event
  happened at the same time. It now equals SAS 9.4 and R.
- MMRM: some standard errors were wrong by about 0.000005, because the search ended one step early.
- The notes of a figure no longer explain a number that `legend_numbers=` took out of the legend.

Corrected before that day:

- `highest=` and `lowest=` counted subjects in the wrong class if `levels=` had a wide class such as
  "Any" before the others, and the numbers were on both sides of 0 or the values were words.
- `ts.combine()` stopped with an error for a table with statistics or levels beside each
  other (`across=`).
- `at_least=` and `keep=` left out a line that has no lines below it, such as "Finished" in a table
  of who finished and the reason of those who did not.
- A geometric mean of values with a 0 gave two notes for `NE`, and with `no_value=""` one note
  without a sign.
- Tables without groups beside each other had a line "All" under each heading of `ts.combine()`.
- `top_rows=` with `"none"` printed the numbers of `"any"` if `across="levels"` stood beside it. It
  now stops, because one number has no place in the columns of the levels.
