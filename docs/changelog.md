# Changes

## 0.1.0, on GitHub, not on PyPI yet

The first version. Names can still change until version 1.0.

The newest changes are at the top:

- **Several results in one row of a forest plot:** `ts.plot.forest(data, ..., by="model")` puts them below each other,
  each with its color, symbol and numbers, and adds a legend. [Example](reference/plot/forest.md#by-several-results-in-one-row).
- **Texts in a figure:** `.add_text("...", loc="upper right", border=True)` writes into a corner, with a border around
  the text. `arrow_to=(9, 48)` draws an arrow from the text to a point. `.stats(border=True)` puts a border around
  calculated results. [Examples](reference/figure/put-something-in.md#add_text).
- **Heights of rows:** `ts.plot.combine([[a], [b]], heights=[2, 1])`. A size that one of the figures has from its own
  `.layout()` is not used in a combined figure, and a warning says so now.
  [Example](reference/plot/combine.md#heights-one-row-higher-than-the-other).
- **Horizontal box plots:** `ts.plot.boxplot(..., horizontal=True)` draws the values from left to right, with the groups
  or visits at the y axis, [the first one on top](reference/plot/boxplot.md#horizontaltrue-the-values-from-left-to-right).
  In horizontal box plots and bar charts, `.axis_table("n")` puts the numbers in columns at the right, and
  `.add_bracket("Placebo", "Drug", y="Week 8")` a bracket.
- **Survival at fixed times in the figure:** `ts.plot.survival(..., at=[12, 24])` prints the percent without the event
  after 12 and 24 months beside the names of the curves, with the texts of the table. `table.plot()` keeps the `at` of
  the table, and `ts.plot.cumulative_incidence` takes a list too. `.stats("at 12")` chooses one of them.
- **P-values below each visit:** `ts.plot.means(..., compare="Placebo").axis_table("n", "p")` prints a row for each
  other group, with the texts of the table. It works the same in `ts.plot.boxplot`, and with `relative_to` in the means.
  `.add_table(data, text="p")` prints your own p-values. It lost a group if the groups came from `ts.subject_data`, and
  two rows for one place are an error now.
- **Shaded areas for means, concentration and hazard:** `.bands()` draws the intervals as areas in place of the error
  bars, and `.bands().intervals()` draws both. The label of the axis no longer says "(95% CI)" when no interval is
  shown.
- **Notes below combined figures:** `ts.plot.combine` left all notes out of the picture. Now they stand below the
  figures, with the text of your own `.footnote("...")`.
- **Figures, order of the rows:** `sort=` and `ascending=` set the order in `swimmer`, `waterfall`, `timeline`, `upset`
  and `missing`, for example `sort=["BOR", "BESTCHG"], ascending=[True, False]`. With the ids in `levels=`, a swimmer
  plot and a waterfall plot show these subjects in this order. Before, a waterfall plot ignored them without a word.
- **Figures, names of subjects:** `named=["1015", "1022"]` writes the ids beside their points in `scatter`, `shift`,
  `hys_law` and `boxplot`. `named="outliers"` names every value beyond the whiskers of a box plot.
- **Numbers and percents in a figure:** `.data_labels("n (%)", format=".0f")` says what stands at the bars, cells and
  areas: `"n"`, `"percent"` or `"n (%)"`. `format=` rounds as the tables do, and in a waterfall plot or a heat map of
  means it rounds the value. It also works in `ts.plot.hys_law`. The percents are also in `.results`.
- **All groups at once:** `.groups(colors=["black", "gray"], linestyles=[...], markers=[...], hatches=[...])` follows
  the order of the legend, also in a `Theme`. `.group("Placebo", ...)` wins, wherever it stands.
- **Outlines:** `edgecolor="black"` colors the outline of `.bars()`, `.inner_bars()`, `.boxes()`, `.areas()`,
  `.cells()` and of one `.group()`, `"none"` removes it. A white or very light area has a dark outline by itself, also
  in a waterfall plot with many bars, in `ts.plot.missing` and in a Venn diagram. The pattern (`hatch`) keeps its own
  color.
- **Lines, symbols and patterns:** every part of a figure takes all look words of its kind, for example
  `.axis_table(fontweight="bold")` or `.intervals(alpha=0.5)`. A line style of your own is `linestyle=(8, 2)`, and
  `linewidth=0` leaves an outline out. New symbols: `"triangle down"` and `"x"`.
  [All of them in pictures, with their names in SAS](guide/figures/line-styles.md).
- **Figures, calls that did nothing or something wrong:**
    - `add_table()` with one number for all groups, such as a p-value for each visit, printed the heading without the
      numbers. It takes the names of visits now.
    - In `ts.plot.roc` and `ts.plot.shift`, new texts for the ticks of one axis also changed the other axis.
    - `add_refline(y=5)` on an axis with names drew a line at the fifth name. It is an error that says which axis to take.
    - A group in `add_line()` has the color that it has in the figure.
    - `.texts({"0": "Fully active"})` renames a group and leaves the numbers of the axes as they are.
    - `.brackets(visible=False)` hides the brackets.
    - Calls without any effect are errors that say why, such as `.legend("lines")` in a bar chart.
- **Figures are new from the ground up.** What changes a number stays in the function. How the figure looks stands behind
  it, as a method with the name of the part: `.x_axis(ticks="every 6", rotation=45)`, `.legend("upper right")`,
  `.group("Placebo", color="gray", linewidth=2)`, `.add_refline(x=12)`. [Figures](guide/figures.md).
    - A picture shows [the name of each part](guide/figures/layout.md) and the method that changes it.
    - `ts.plot.Figure(data, x="week", by="arm")` draws your own numbers: lines, points, bars and rows of text below.
    - `ts.plot.Theme()` keeps the look of a study or a journal for every figure.
    - Names of groups stand at the lines if there is room, otherwise in a legend.
    - All 36 figures work this way: what you learn for one is true for the others.
    - `ongoing={"EOTSTT": "ONGOING"}` puts an arrow at the end of a lane in the swimmer plot.
    - `ts.plot.heatmap(data, ["albumin", "copper"])` shows correlations, with a color bar.
    - `ts.plot.pairs(data, ["albumin", "copper", "age"])` shows every pair of columns: histograms, scatter plots and
      correlations.
    - `ts.plot.missing(data, "weight", x="visit")` shows which values are missing at each visit.
    - `ts.plot.combine([[a, b], [c]], letters=True)` puts [several figures into one](guide/figures/combine.md), with one
      legend for all if they share it.
    - `event_when={"albumin": "low"}` in `ts.plot.roc` compares a score of which low values indicate the event with one of
      which high values do.
    - `.results` of a forest plot has the p-values that the table prints, also those for interaction. With
      `.p_values("wilcoxon")` and subgroups it had those of the t-test. The table and the figure were right.
    - An infinite value counts as missing, and a warning names its column.
    - A word of another tool, such as `hue=` or `bins=`, is an error that says what to write here.
    - No text is cut or covered. If a figure is too small, the error says which size it needs.
    - `plot.numbers` has the numbers that are drawn, and `plot.results` the statistics, not rounded.
- **A table with many groups stays readable in a terminal.** If it is wider than the window, its columns come in blocks
  below each other, each with the names of the rows.
- **A table in Excel**: `tr.Report(table).save("table-1.xlsx")`, one sheet for each table. [Files](guide/files.md). Every
  [example page](examples/index.md) has the Excel file to download, tables and figures.
- **A column with the number of subjects in each row**: `total={"first column": "N"}` in `ts.counts`, if the levels stand in
  columns. New examples: [worst laboratory grade in columns](examples/lab-grade-columns.md), [low and high values by group
  of tests](examples/lab-low-high.md) and more limits in [liver tests](examples/lab-liver.md).
- **Three new pages**: [Table 1 in Python](guide/table-1.md), [adverse event tables from ADaM](guide/adverse-events-adam.md)
  and [for users of gtsummary](guide/gtsummary.md), with the functions of both packages side by side.
- **All pages in one list for AI assistants**: [llms.txt](https://vthanik.github.io/tabsummary/llms.txt).
- **The decimal comma changes only numbers of the package.** Names from your data stay: a category `10.5% cream`, a
  group `0.5`, a reason in a listing. The label of percentiles changes with its numbers: `P2,5; P97,5`. Numbers with
  three decimals line up with whole numbers, also in Word and PDF.
- **A figure of a table with a decimal comma** prints 0,185 as the table does, not 0.185. `decimal_mark="."` in the
  figure changes all its numbers back.
- **`subject_data(...).texts()` and `.abbreviations()` also apply to `.model()`** and its figure.
- **`.p_values({"age": False})` is no error** if the table has no other column to test. In `ts.combine`, the other tables
  keep their p-values.
- **An own test may return 1.0000000000000002**: a p-value that misses 0 or 1 only by rounding is accepted.
- **`missing=True` in `ts.summary` always gives the row.** For numbers it was silently left out when the table showed
  `n`. [Example](reference/summary.md#missing-show-missing-values).
- **No p-value for one column**: `.p_values({"AGE": False})`. [Example](reference/p_values.md#no-p-value-for-one-column).
- **Numbers with a decimal comma**: `.texts(decimal_mark=",")`, for one table or for all tables and figures of a study.
  [Example](reference/texts.md#numbers-with-a-decimal-comma).
- **An own test that returns no p-value** raises an error that names the function and the column.
- **Questions in everyday words**: [the page of questions](guide/questions.md) starts with "How do I show a value
  that nobody has?" and others that people ask in forums.
- **`ts.describe` is new from the ground up.** Each column now has the details that fit its type: statistics and a small
  histogram for numbers, counts for text, first and last date for dates. It starts with "Look at": a word written in two
  ways, a date that does not exist, text among numbers, a repeated 99. `ts.describe(data, "race")` shows one column in
  full, `by="sex"` compares groups, and rows without a group are the group `(missing)`. `.frame` and `.counts` have the
  numbers. The other parameters, `.stats()` and `subject_data(...).describe()` are gone: for a report, use
  `ts.summary`. [Get to know your data](guide/first-look.md).
- **New page [Check study data](guide/check-data.md)**: spellings, wrong and late dates, records entered twice, absent
  visits, two versions of a file. Each check in pandas and in Polars.
- **`.rows_behind("Max")`**, `"Min"` and `"Missing"` return only the rows with these values.
  Before, they returned every row of the group.
- **One wrong date does not stop `where` any more**: `{"AESTDTC": ">2024-06-30"}` leaves it out, and a warning names it.
- **`.p_values(mark_tests=True)`** puts a small letter behind each p-value, and a footnote for each letter names the
  test. [Example](reference/p_values.md#mark_tests-which-test-belongs-to-which-p-value).
- **`.p_values()` works in a cross table without groups**: it tests the rows against the columns, and the p-value stands
  below the table. [Example](reference/crosstab.md#p_values-test-the-rows-against-the-columns).
- **`.show_fit()`** adds a line below the table of a model, such as N, R² and adjusted R². [Example](reference/model.md#show_fit-how-well-the-model-fits).
- **Notes count subjects, not rows**: `Related to study drug: includes 4 subjects with a missing value.` If
  only some records of a subject are left out, the note says so: `12 records of 4 subjects`. A name such as `AEREL` is
  not printed in such a note any more; with `labels` the note uses your label.
- **`subjects.n`** is the number of subjects, for a title: `f"Placebo (N = {placebo.n})"`.
  [Example](reference/subject_data.md#n-the-number-of-subjects).
- **Two programs for one table stand in tabs**, "Simple" and "Short", with the report below them. For example
  [events by class and severity](examples/adverse-events-severity-class.md).
- **`.texts()` can change a text in one place only**: `{"Smoker > Yes": "Current"}` leaves the other "Yes" alone.
  [Example](reference/texts.md#change-a-text-in-one-place-only).
- **A new name of a group is used everywhere.** `.texts({"Placebo": "Control"})` left "minus Placebo" in the
  heading beside it, and "Placebo: 3" in a note.
- **The heading says `n (%)`** in tables of events and in cross tables, if no label says it.
- **A table of events says how subjects are counted**: "Each subject is counted once in each row and can be in more
  than one row." The note is there only if a subject can be in more than one row.
- **The notes name the estimate**: a median difference is a Hodges-Lehmann estimate, and a standardized difference is
  divided by the pooled SD.
- **"Abbreviation:" for a single one**, and OR, HR and RR are explained only in a table with that ratio.
- **Better hints for a word written in another way**: `"event free"` said "Did you mean 'event rate'?", another
  statistic. Now it says `'event-free'`.
- **The note of a difference in means says how the variances are used**: "t interval, unequal variances". With
  `.p_values("t test", equal_variances=True)` the p-value had equal variances and the interval beside it had not, and
  no note said so. `.compare(..., equal_variances=True)` uses equal variances for both.
- **Run every example without a download.** The [first page](index.md#try-it-now) and [Your first
  table](start.md) start with a program that reads its data from this website. Anybody can copy and run it.
- **A skill for AI assistants.** Claude Code, Codex, Cursor and others can learn how to use the package. [How to install
  it, with prompts to copy](skill.md).
- The note of `at_least` names the terms if the table has classes: "Preferred term: rows with at least 5% in any
  group are shown." A class can have 5% and be missing, because none of its terms has.
- **A page on [installation](install.md)**: Windows, uv, Jupyter, how to update, and what to do if it fails.
- **`where` selects a time of the day**: `where={"TIME": ">=08:30"}` for a column with times. The guide shows how to
  [select dates and times](guide/order.md#select-dates-and-times).
- `help()` of `.compare()` lists every measure.
- The menu of the examples has short names: "By severity" below "Adverse events". The full title is on the page.
  A small T, F or L in a box before each name says table, figure or listing.
- The guide shows printed pages of [tables that are too long or too
  wide](guide/files.md#tables-that-are-too-long): the headings that are repeated on the next page, and the columns
  of each page.
- [`ts.listing`](reference/listing.md) shows each single value in a grid, for example the
  [drug concentrations of each subject](examples/concentration-subjects.md), with statistics below or beside the
  values. A value can print as text, such as `BLQ`, and letters mark values with a reason, also those that the
  statistics leave out.
- 52 new [example pages](examples/index.md), for example an [overview with serious events in their own
  block](examples/adverse-events-overview-serious.md), [serious events with related and fatal
  ones](examples/serious-adverse-events.md), [one event of interest](examples/adverse-events-of-interest.md),
  [events after each dose](examples/adverse-events-dose.md), vaccine reactions, liver events and the
  [effect of food](examples/food-effect.md) on a drug.
- **Every order works in both directions.** `ascending=True` puts the smallest number first, and `ascending=False`
  sorts from Z to A, as in pandas: `sort="High Dose", ascending=True`. It works in `ts.counts`, `ts.summary`,
  `ts.describe` and in the figures with `sort`. With a list in `sort` it is a list, and with a dictionary a dictionary.
- `ts.summary`: `.stats("mean (sd)")` no longer adds a row such as "Weight (kg), missing", which nobody asked for.
  A note counts the missing values for each group. `missing=True` prints the row.
- `.blank_lines(after="AVISIT")` adds an empty row after each block of a column of your data, and
  `.blank_lines(every=5)` after every 5 rows. `False` removes them. These replace the numbers of heading levels and
  the word `"rows"`: instead of `.blank_lines(2)` name the inner column, instead of `"rows"` write `every=1`.
- [Adverse events by class, term and maximum severity](examples/adverse-events-severity-class.md) has a column for
  each severity, for moderate or severe, and for the total. Each class is a heading with a row `Any event`, and
  each treatment has its own page.
- Tables that printed something else than you wrote now do it, or say what to write:
    - A sort by a column of numbers takes the smallest number of each row, and no longer the first one in the file.
    - The first rows, such as "Any adverse event", keep their own label if no term reaches `at_least`.
    - `ts.from_numbers`: a dictionary in `rows` or `within` gives the heading of the first column.
    - `.texts({"5": ...})` no longer replaces numbers in cells.
    - The note of a comparison names an interaction such as `adjust=["AGE*SEX"]`, and the note of a trend test
      names the `scores`.
    - `.stats("cv (ci)")` printed the interval of the mean behind the CV. It is an error now, as is a statistic in
      brackets outside the braces, as in `"{mean:.1f} (sd)"`.
    - `.compare()` refuses words that only a function of `ts.stat` knows, such as `paired`. They had no effect, or
      gave a wrong test for separate groups.
    - `.precision()` warns if the table does not show the statistic that you name.
- [Example data](data.md) shows how to read the files from the website, without a download.
- New examples: [drug concentration over two days](examples/figure-concentration.md), and
  [of each subject, with the mean](examples/figure-concentration-subjects.md).
- New example: [best overall response by dose, one page for each line of therapy](examples/response-dose.md).
- `split_by`: a subgroup without a value that other subjects have, such as no complete response, no longer gives a
  warning.
- [Group by a column of the analysis data](guide/subjects.md#group-by-a-column-of-the-analysis-data) shows what to
  do if the group has another name there, and if the subjects do not have it at all. The error message now says
  it too.
- `ts.counts`: `missing_first=True` puts the row for missing values at the top. It replaces `"missing"` in `sort`.
- "Percentages are based on ..." no longer prints if the table shows this number: in a row `n` or in a total.
- `at_risk` in `ts.counts`: the rows below a restricted row, such as the severities of an event, had the
  denominator of the whole group. They now have that of the row.
- `at_risk` gives a warning if somebody who cannot have an event has it in the data, for example a woman with a
  prostate disorder. Such an event was left out without a word.
- `at_risk` accepts a condition with a column of the subjects and one of the events together.
- `ts.over_time`: a change from baseline now has the decimals of its value in every test. With several tests, one
  of them could show one decimal more.
- `ts.over_time`: if the data hold several tests, the error message now names `within`, which shows them all.
- Twelve longer examples now show a simple version first, without loops, and the short version below it.
- The documentation shows all tests of a dataset together, and examples with laboratory values, ECG, medications,
  medical history and protocol deviations. Many pages had only one test, such as the systolic blood pressure.
- `ts.counts(unit="events")` shows `n (%)` below the heading of each group. A note explained "n = number of
  events", but the table had no n.
- `ts.counts` no longer explains what percentages are based on if the table shows none.
- `.show_n(False)` also hides the rows with N of a combined table, and a note removed with `.texts()` in one part
  of a combined table no longer leaves the name of the part behind.
- [`.show_n(False)`](reference/show_n.md) hides the numbers of subjects in the headings, and
  `.show_n("(N={n})")` prints them in your own words.
- A combined table can change `N = {n}` with `.texts()`, also if `ts.subject_data(...).texts()` changed it
  before. That stopped with an error.
- If `.stats()` gives some rows of `ts.counts` a cell of their own, the headings no longer name the cell of the
  other rows.
- [`.to_docx()`](guide/files.md#insert-final-tables-into-your-own-word-document) of a report inserts a final
  table or figure into your own Word document, where you wrote a mark such as `[Table 1]`.
- [Each function of `ts.stat`](reference/stat.md) has its own place in the reference, with all parameters and
  examples.
- The results of [`ts.stat`](reference/stat.md) print a title and one line for each value, or a table if
  there are several. Before, everything stood in one long line.
- If nobody had an event, `ts.counts` prints the row `Any event` with `0` in each group.
  [Before](examples/no-data.md), it printed "No subjects with an event". `.texts()` changes the name of the row.
- Tables have 9 points in PDF, Word and RTF, and 10 points on a screen, as in the new version of
  `tabreport`. [`.page(font_size=8)`](guide/files.md) sets another size for both.
- Notes that a reader knows anyway no longer print, for example how many values each visit is based on, that
  bars hold whole days, or that groups in a figure stand beside each other to be readable.
- Tables on a screen use the system font of your computer, as `great_tables` does: San Francisco on a Mac,
  Segoe UI on Windows, for example Ubuntu on Linux. The numbers stand below each other. Files and figures
  keep their fonts.
- Tables and figures have fewer footnotes. "Each subject is counted once per row.", "Events = all recorded
  events" and the line of abbreviations no longer print. Only a sign in place of a value is explained, such
  as `NE, not estimable`. [`.abbreviations()`](reference/abbreviations.md) explains the statistics for a
  journal, and `.abbreviations({"AE": "adverse event"})` your own words.
- If the cells of `ts.counts` show something else than `n (%)`, the heading of each group
  [names it](guide/events.md#count-subjects-and-events), for example `n (%) [events]` below `N = 86`.
- Values are centered below their heading in Times New Roman and Arial, for example with `tr.journal`. In
  the usual fonts, on a screen and in files, the numbers stand below each other.
- `ts.summary(..., unit="events")` summarizes [all events of a subject](reference/summary.md#unit-summarize-events-and-not-subjects),
  for example the mean duration of all adverse events. N in the heading stays the number of subjects.
- `not_worse_by` and `equal_within` also work for a difference of means, with or without `adjust`, `strata`
  and `ts.mmrm()`, and in `ts.stat.t_test`.
- `.headings("column", levels=1)` gives only the outer labels, such as the parameter or the system organ
  class, a column of their own.
- `ties="exact"` in a Cox model is now the exact method of SAS: the true times of tied events differ, but
  their order is not known. The method that had this name until now, called `"exact"` in R, is
  `ties="discrete"`, as in SAS. If you used `ties="exact"`, check which of the two your analysis plan means.
- Examples: [a figure and a table on one page](examples/figure-with-table.md),
  [the hazard over time](examples/figure-hazard.md), [subjects on and off treatment](examples/figure-states.md),
  [a profile of adverse events](examples/figure-radar.md) and [a scatter plot for each
  pair of measurements](examples/figure-pairs.md).
- Example: [adverse events by descending frequency](examples/adverse-events-descending.md). The user guide
  shows [three common orders](guide/events.md#sort-the-rows-by-descending-frequency) of classes and terms.
- `.texts({"Placebo": "Placebo (N = {n})"})` writes the number of subjects into the heading of a group, for
  example above [subgroups beside each other](reference/texts.md#show-n-above-subgroups).
- `.texts({"Abbreviations: ...": ""})` removes the line of abbreviations of a table.
- `.precision(".3f")` on a table of correlations says that `.precision(r=".3f")` is the right call.
- The footnote of a box plot, and `.tables`, name the definition of the quartiles as "empirical distribution
  function with averaging" instead of "SAS percentile definition 5". The numbers are the same.
- The footnotes of a rate say "the time at risk" instead of a column name such as `days`, unless the column
  has a label.

Fixed since the package became public on 29 December 2026:

- A visit without a time point, such as Baseline, lost all its rows with `within=["AVISIT", "ATPT"]` in `ts.counts`,
  `ts.crosstab` and `ts.summary`, if the time point was empty. If your data have such rows, make the table again.
- The footnote on subjects with a missing value counted only the last of two nested flags of the same name.
- `ts.combine` with `.headings("column")` moved the labels one column to the left if a heading had the same text as
  the only block below it.
- Several footnotes now say which block or row they are about, and the meaning of n and N fits a table with a
  column of denominators.
- `known=` no longer counts empty cells that `levels=` gives a row of their own.
- `percent_of` in `ts.counts`: if `levels` had ranges such as `">=60, <70"` or joined values, 100% counted only
  the subjects whose value also occurred among the events, so the percentages were too high. 1 of 2 subjects
  could print as `1 (100)`. 100% is now every subject of the range. If you used `percent_of` with a column of
  the subjects, make the table again.
- The p-value beside `"mean ratio (ci)"` came from the test of the original values, so it could
  contradict the interval. The test now uses the logarithms, as the interval does. The same applies to a
  table with a geometric mean and no mean or median.
- MMRM with `df="satterthwaite"`: the tests of a predictor with several degrees of freedom, such as
  `ARM*VISIT`, used the first level as reference where SAS uses the last. In our example the p-value was
  0.2003 instead of 0.2021. Means, differences and their intervals were right.
- `at_least` in a table with `within`: a block without a frequent row is left out with its heading.
- `missing=False` with several columns or blocks: the footnote now gives the right number of missing rows.
- `ts.combine`: the heading above the row labels came from the first part, even if it did not fit the others.
- A response such as `No response (SD, PD)` no longer adds "SD, standard deviation" to the abbreviations.
- A table of survival times without a percentage no longer says what its percentages are based on.
- `cumulative_incidence`: the standard error was wrong by up to 0.0017 if two types of event occurred at
  the same time. It now agrees with SAS 9.4 and R.
- MMRM: some standard errors were wrong by about 0.000005, because the estimation stopped one iteration
  too early.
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
- `.compare("all pairs", adjust=[...])`: `.tables["model tests"]` could list the same test twice.
- `.p_values()` beside a `"median difference (ci)"` used the t test if the table also showed the mean. It
  is now the Wilcoxon test, and a table that compares means and medians has a p-value for each.
- `ts.counts` with a column of the subjects in `percent_of`: a row without an event printed `0/0`. It now
  prints `0/4`. The rates of such a table are now based on the time at risk of the same subjects, for example
  of all women. Before, it was the time of the whole group.
- `ts.counts(highest="AESEV")` with a row `"any"` in `top_rows`: the severities below this row were percentages
  of the whole group, although `percent_of` said something else. They are now the same as without this row.
- `ts.counts(highest="AESEV", percent_of="row")`: the groups of a severity did not add up to 100%.
- `ts.counts(highest=...)`: a note now says that a subject whose worst value is not named in `levels` is not
  shown at a lower value.
- `ts.counts(time_at_risk=...)` accepts several rows for a subject in `out_of`, one for each period. The
  times are added up.
- `ts.counts(...).compare(...)`: the levels inside a row, such as the severities of a term, had no comparison.
- `ts.crosstab` with two columns in `percent_of` stopped at the next step, such as `.stats()`.
- `within=["SEX", "AVISIT", "ATPT"]`: a time point that a visit never has is no longer printed.
- `ts.summary(sum_of="cost")` accepts several rows for a subject.
- The note `Fisher exact test for None` appeared if a row had no event. It is gone.

Added since the package became public:

- [`.abbreviations({"AE": "adverse event"})`](reference/abbreviations.md) explains abbreviations in the last
  footnote.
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
- `ts.counts(unit="doses")` counts the rows of the data and not the subjects.
  [An example](reference/counts.md#unit-count-rows-and-not-subjects).
- `ts.counts(across=["levels", "stats"])`: the statistics in columns below each value, and `place="below"`:
  the groups as rows.
- `ts.counts(top_rows={"Any adverse event": "overall"})`: one row above all blocks.
- `ts.counts(flags={"Serious": {"AESER": "Y", "Fatal": {"AEOUT": "FATAL"}}})`: a condition below a condition.
- `ts.counts(sort="effect")` starts with the largest difference of `.compare()`, `"missing"` puts the row for
  missing values first, and a dictionary can also sort the blocks of `within`.
- `ts.counts(keep=...)`: a row also has `row.rate` and `row.event_rate`.
- `levels`: a dictionary in the dictionary holds the values below one row, and `range(65, 75)` means
  `">=65, <75"`. If the blocks have different values, each shows its own.
- `known=["RACE"]` and `missing=["RACE"]`: a list names the columns that get the row.
- `.stats(rate_ci="byar")`: the method for the interval of a rate.
- `.stats(["Subjects: n", "Share: %"])` for categories: your own label for the first statistic too.
- A note counts the subjects of 100% whose value for a condition is missing: `Percentages include 3 subjects
  with missing CHG.`
- Conditions in notes are written in words, such as `Age of 65 or more`, and equal notes of several columns
  are one note.
- `ts.crosstab(rows="TRT01A")`, a column of the subjects, prints N behind each row.
- `.blank_lines(every=1)`: an empty row between all rows, for a list without blocks.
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
  `Percentages are based on subjects with a non-missing value.`, `NE, not estimable`. The numbers are the same. If you replace a footnote with `.texts()` or `texts`,
  use the new text as the key.
- The names of some methods in `.tables` and in the results of `ts.stat` have a new wording too, for
  example `Welch t test on the log scale`.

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
