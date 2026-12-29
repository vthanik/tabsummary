# Changes

## 0.1.0, on GitHub, not on PyPI yet

The first version. Names can still change until version 1.0.

Fixed since the package became public on 29 December 2026:

- The p-value beside `"mean ratio (ci)"` came from the test of the original values, so it could
  contradict the interval. The test now uses the logarithms, as the interval does. The same applies to a
  table with a geometric mean and no mean or median.
- `cumulative_incidence`: the standard error was wrong by up to 0.0017 if two types of event occurred at
  the same time. It now agrees with SAS 9.4 and R.
- MMRM: some standard errors were wrong by about 0.000005, because the estimation stopped one iteration
  too early.
- The footnotes of a figure no longer explain a number that `legend_numbers` excludes from the legend.
- `.p_values(correct_for="dunnett")` and `"tukey"` beside a ratio of geometric means adjusted the p-value
  of the original values. They now use the logarithms, as the test does.
- `correct_for="dunnett"` and `"tukey"` returned the p-value of a test of means when the table used a
  Wilcoxon test or your own test, and they counted the subjects of pooled groups (`pool`) twice. Both cases
  now raise an error that suggests `correct_for="holm"`.

Added since the package became public:

- `ts.crosstab(...).tables["cells"]`: the column `expected`, the expected count if rows and columns are
  independent. With `total`, the totals are rows without a category.
- `ts.crosstab(..., missing=False)`: one footnote counts the rows with missing values, for example
  `Excluded: 36 rows with missing values.` Before, there were two, one for each side.
- `ts.model(kind="linear").tables`: R squared, adjusted R squared and the residual standard deviation in
  `"fit"`, the type 3 sums of squares in `"tests"`, the residual and total rows in `"overall test"`, and
  the variance inflation factor `vif` in `"estimates"`.
- `ts.model(kind="logistic").tables`: the area under the ROC curve and the Cox-Snell R squared in `"fit"`,
  and the Hosmer-Lemeshow test in `"goodness of fit"` and `"goodness of fit groups"`.
- `.p_values(correct_for="dunnett")` and `"tukey"` after `.compare(..., adjust=[...])` and `strata=[...]`,
  for the adjusted means of a linear model.
- `ts.plot.heatmap(df, columns).numbers`: the p-value and the 95% confidence interval of each correlation.

- Conditions in `where`, `flags` and `at_risk`: `"!=N"` for any other value, `"!="` for a value that is not
  missing, and dates such as `">=2024-02-01"` and `"<=2024-02"`.
- `percent_of` in `ts.counts` and `ts.crosstab` accepts a list of columns, such as `["PARAM", "AVISIT"]`.
- `total` in `ts.crosstab` accepts a dictionary with a position and a label for each total.
- `VISIT` is sorted by `VISITNUM`, and long names by their shortened column, such as `AVALCAT1` by
  `AVALCA1N`.
- `ts.over_time(..., at="Week 24")` accepts a single visit.
- If a subject has several rows for one visit, the message names the column that distinguishes them.
- New footnotes count the subjects without a row in the data, rows without a visit or a group, and results
  that are text instead of a number, such as `<0.1`.
- Warnings for two units in one mean, and for a visit in a mixed model that only repeats another visit.

Changed since the package became public:

- `.stats(["mean (sd)"])`, a list with one string, gives the label its own row. The text `"mean (sd)"` still
  prints beside the label.
- `table.tables` no longer lists the names in SAS and R. They are in
  [SAS and R equivalents](guide/names.md#the-data-frames-in-tables).
- The footnotes of tables and figures have a new wording, in the style of a study report:
  `Each subject is counted once per row.`, `Percentages are based on subjects with a non-missing value.`,
  `NE = not estimable.` The numbers are the same. If you replace a footnote with `.texts()` or `texts`,
  use the new text as the key.
- The names of some methods in `.tables` and in the results of `ts.stat` have a new wording too, for
  example `Welch t test on the log scale` and `SAS percentile definition 5`.

Fixed before that date:

- `highest` and `lowest` counted subjects in the wrong class if `levels` had a wide class such as `Any`
  before the others, and the values were text or included both negative and positive numbers.
- `ts.combine()` raised an error for a table with statistics or levels beside each other (`across`).
- `at_least` and `keep` removed a row without rows below it, such as `Completed` in a table of completion
  and reasons for discontinuation.
- A geometric mean of values that include 0 gave two footnotes for `NE`, and with `no_value=""` a footnote
  without a symbol.
- Tables without groups, placed beside each other with `ts.combine()`, had a row `All` under each heading.
- `top_rows` with `"none"` showed the numbers of `"any"` in a table with `across="levels"`. It now raises an
  error, because a single number does not fit into the columns of the levels.
