# Changes

## 0.1.0, not published yet

The first version. Names can still change until version 1.0.

Corrected before it was published:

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
