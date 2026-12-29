# Changes

## 0.1.0, on GitHub, not on PyPI yet

The first version. Names can still change until version 1.0.

Fixed since the package became public on 29 December 2026:

- `percent_of` in `ts.counts`: if `levels` had ranges such as `">=60, <70"` or joined values, 100% counted only
  the subjects whose value also occurred among the events, so the percentages were too high. 1 of 2 subjects
  could print as `1 (100)`. 100% is now every subject of the range. If you used `percent_of` with a column of
  the subjects, make the table again.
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

- `ts.survival`: `"ci"` in a row of its own after `"event-free"`, `"q1"`, `"q3"` or `"follow-up"` printed the
  interval of the median. It now prints the interval of the statistic before it.
- `.stats("q1 (ci)")` in `ts.summary` printed the interval of the mean. It now raises an error, because there
  is no interval for a quartile there.
- `time=["AVISIT", "ATPT"]`: a visit without a time point, such as the baseline, was left out. It now has its
  own rows.
- `"{geometric cv}%"` printed two percent signs in the row label.
- Two columns in `by`, such as period and dose in a crossover study: if the second column changed within a
  subject, a value was counted in groups that it does not belong to. It now counts only in the group of its
  own row.
- `ts.combine(beside=True)`: a row that only the right table has could stand between a heading and its rows.
- `ts.combine`: the text for N that was set with `.texts()` on `ts.subject_data` was lost, N was printed
  again below an interval, and a note of several tables was repeated for each of them.
- `.precision(percent=".1f")` also applies to 100 percent: `86 (100.0)`. Without `.precision()`, it stays
  `86 (100)`.
- `.texts()` twice for the same text: the last one counts. Before, the second one was ignored if both were
  set on `ts.subject_data`.
- `ts.combine(beside=True)` lost a text for N that was set with `.texts()`, and printed a space before the comma
  of an interval if two laboratory tests have different numbers of decimals.
- `ts.over_time(across="values").compare(...)` stopped with an error. It now adds one column for each value, or
  only for the one in `of`: `.compare("Placebo", of="CHG")`.
- The label in `within={"PARAM": "Laboratory test"}` was ignored. It is now printed above the rows.
- `.texts({"Characteristic": "Parameter"})` was accepted and did nothing. It now raises an error that shows
  the right step.
- `ts.combine` accepts a table with a comparison above a table without one.
- `ts.combine([a, b]).blank_lines()` adds an empty row between two tables without blocks.
- `levels=None` in a call no longer removes the `levels` of `ts.subject_data`.
- `ts.over_time(within=["PARAM", "TRT01A"])`: all groups of a laboratory test have the same number of decimals.
- `split_by("TRT01A")` when `TRT01A` is also the column in `by`: each part has only the column of its group.
- `.compare()`: `"difference (se)"` printed `NE`, although the standard error was known. For a ratio, `(se)`
  now raises an error, because the standard error belongs to its logarithm.
- `.compare(place="below")`: two calls stood in the reverse order, and with several rows of statistics the
  comparison could stand between them. It now stands below all rows of its column.
- `.compare("Placebo", "difference at 6 (ci)", place="beside")` stands in the row of month 6.
- `ts.survival`: at time 0, the percentage without the event is 100.0 with the interval (100.0, 100.0),
  and not `NE`.
- The note `Not shown` names the section that it belongs to.
- `.p_values()` beside a `"median difference (ci)"` used the t test if the table also showed the mean. It
  is now the Wilcoxon test, and a table that compares means and medians has a p-value for each.

Added since the package became public:

- Abbreviations: the last footnote of a table now explains them, for example `Abbreviations: CI, confidence
  interval; SD, standard deviation.` Add your own with
  [`.abbreviations({"AE": "adverse event"})`](reference/abbreviations.md), or remove the footnote with
  `.abbreviations(False)`.
- `ts.linear(log=True)` fits the logarithms of the values. `ts.model` then shows adjusted geometric means and
  their ratios, for example for a crossover study of drug concentrations.
- `.p_values(statistic=True)`: the test statistic beside each p-value.
- `.p_values(place="below")`: the p-value in a row of its own, also without `.compare()`.
- `.p_values("wilcoxon")` for ordered categories, if `levels` gives their order.
- `"median difference (ci)"`, `"q1 difference (ci)"` and `"q3 difference (ci)"` in `.compare()` of a
  `ts.survival` table, with the interval of Kosorok, and `ts.stat.survival_quantile_difference()`.
- `ts.survival`: `"cumulative events"`, the subjects with the event up to a time, and `"event-free (se)"`.
- `ts.survival(..., at=[180, 365], across="stats")`: the times as rows and the statistics as columns.
- `"adjusted mean (se)"` and `"adjusted mean (ci)"` in `.compare()` with `adjust` or `strata`.
- `.tables["comparisons"]`: the column `log_std_error`, the standard error of the logarithm of a ratio.
- `ts.stat.beta_posterior(events, out_of, prior=(1, 1), above=0.3)`: the mean and the credible interval of a
  proportion with a beta prior, and the probability that it is above a limit.
- `ts.stat.life_table(..., closed="right")`: intervals that contain their upper and not their lower limit.
- Sections of `within` show their N if the column belongs to the subjects, such as sex.
- Treatments below each other show their N behind the name with `.headings("column")`:
  `Placebo (N = 86)`. [Vital signs, statistics in columns](examples/vital-statistics.md) shows it.
- `ts.combine([baseline, reasons])`: a list of tables, without headings.
- `.headings("row", names=["Characteristic"])` names the column of the labels.
- `.blank_lines("rows")`: an empty row between all rows, for a list without blocks.
- `.stats(no_value="NA")` also prints `NA` for a percentage of an empty group. Without it, the cell stays `0`.
- `.headings("column", names=["Test", None, "Category"])`: `None` leaves out a column of labels.
- `safety.split_by("SEX")`: the subjects of each subgroup, for a table or a page of its own.
  [Subgroups](guide/subgroups.md) has all ways.
- `.headings(groups="rows")`: one row for each treatment, with its statistics, the comparison and the p-value
  beside each other.
- `ts.model(..., show=[...])`: the table shows only these predictors, and a note names the others.
- `known=True` in `ts.summary` and `ts.over_time`: a row with the number of subjects who have a value.
- Dates have a mean, a median and percentiles, and `.precision(date="%d %b %Y")` sets their format. By
  default, a column of dates now also shows the median. The difference of two dates is a number of days.
- `ts.correlations(data, columns)`: a table with the correlation of each pair of columns, with intervals,
  p-values and stars. It has the numbers of `ts.plot.heatmap(data, columns)`.
- `ts.summary(..., missing_column=True)`: the number of missing values of each variable in a column of its
  own.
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

- `.p_values(stars=True)`: stars behind small p-values, with a footnote that explains them. `stars=[0.1, 0.05,
  0.01]` sets your own limits.
- `{stars}` in a cell of `ts.model(...).stats()` and `.compare()`, for stars behind the effect:
  `"difference (se){stars}"`.
- `.p_values("anova", letters="tukey")`: letters behind the means. Groups that share a letter do not differ
  significantly.
- Conditions in `where`, `flags` and `at_risk`: `"!=N"` for any other value, `"!="` for a value that is not
  missing, and dates such as `">=2024-02-01"` and `"<=2024-02"`.
- `percent_of` in `ts.counts` and `ts.crosstab` accepts a list of columns, such as `["PARAM", "AVISIT"]`.
- `total` in `ts.crosstab` accepts a dictionary with a position and a label for each total.
- `VISIT` is sorted by `VISITNUM`, and long names by their shortened column, such as `AVALCAT1` by
  `AVALCA1N`.
- Figures with dates: a column of dates gives a calendar axis in `scatter`, `ecdf`, `histogram`,
  `swimmer`, `timeline`, and as `time` in `means`, `lines`, `boxplot` and `concentration`. New for it:
  `"ticks": "every 3 months"`, dates in `"min"`, `"max"` and `x_lines`, the key `"format"`, and
  `width="month"` in `histogram`. See [Dates on an axis](guide/figures.md#dates-on-an-axis).
- The difference between two dates, `df["end"] - df["start"]`, is used as a number of days.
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
  `NE, not estimable`. The numbers are the same. If you replace a footnote with `.texts()` or `texts`,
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
