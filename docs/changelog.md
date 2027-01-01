# Changes

What the version on GitHub can do. The newest change is at the top.

## Version 0.1.0 (not finished yet, and not on PyPI)

Names can still change until version 1.0.

### Tables

A table is built in steps. [`ts.table`](reference/table.md) says what stands beside each other, and each step adds rows or
columns. If you type another word, the error shows the line to write.

- **Say what a page without records prints**, also in the middle of the page:
  [`.no_data("No subject had an event.", valign="middle")`](reference/table/look.md#no_data).
- **Say once who is counted.** [`ts.subject_data`](reference/subject_data.md) holds the subjects and their treatment.
  Every table of the study then has the right N, also for data without a treatment column, such as adverse events.
- **Count subjects and events** with [`.add_count()`](reference/table/add_count.md): categories, terms within their
  class, a limit such as `at_least="5%"`, the most frequent first.
- **Write a cell as it should read**: `stats="n (%) [events]"`, `"mean (sd)"`, `"median (q1, q3)"` or `"mean (90% ci)"`
  in [`.add_summary()`](reference/table/add_summary.md). [All statistics](guide/stats.md).
- **LaTeX for an article** through `great_tables`.
  [How to use it](reference/table/to_great_tables.md#latex-for-an-article).
- **Separate the thousands** with a comma in the format, as in Python: `.precision(mean=",.1f")` or
  `stats="{mean:,.1f}"` prints 1,234.5. [All formats](reference/table/precision.md).
- **Put columns where you need them.** `columns=["TRT01A", "SEX"]` nests them, `sections` gives each visit a heading,
  `pages` a page, and `subgroups` repeats the rows. [Sections and pages](guide/combine.md).
- **Say what 100 % is** with `percent_of`: all subjects, those with a value, the row, or a column, as in a
  [shift table](guide/shift.md).
- **Count each subject once at the worst grade** with [`per_subject`](guide/events.md#show-the-highest-grade).
- **Compare the treatments** with [`.add_comparison()`](reference/table/add_comparison.md): differences, ratios,
  intervals and p-values, adjusted, stratified, paired, with a correction for several tests, or with a test for
  interaction. Write the method in the word: `"difference (95% miettinen-nurminen ci)"`.
- **Show the time to an event** with [`.add_survival()`](reference/table/add_survival.md): medians, the percentage at 12
  months, and the hazard ratio beside them.
- **Show event rates** per 100 patient-years with [`.add_rate()`](reference/table/add_rate.md).
- **Show a regression model** with [`.add_model()`](reference/table/add_model.md): linear, logistic, ordinal, Poisson,
  negative binomial, Cox and MMRM. `value=["AUC", "CMAX"]` fits one model for each outcome, `separate=True` one for each
  predictor.
- **Put several data frames in one table.** [`.add_part()`](reference/table/add_part.md) starts a part with its own data.
- **Print numbers that another program calculated** with [`.add_numbers()`](reference/table/add_numbers.md).
- **Show correlations** with [`ts.correlations`](reference/correlations.md).
- **Print a decimal comma** with [`.texts(decimal_mark=",")`](reference/table/look.md#texts): 1,5 and 45,1; 80,2. Texts
  of your data stay as they are.
- **Ask who is in a cell.** [`.explain("Rash", "High Dose")`](reference/table/explain.md) shows the rows of your data,
  the formula and the method behind one number.
- **Take the numbers out.** [`.numbers`](reference/table/numbers.md) is a data frame with every number, not rounded.
  Its column `row` says in which printed row a number stands.
- **Choose the decimals** with [`.precision()`](reference/table/precision.md): for a statistic, a row or a laboratory
  test, or as many as your data have. Halves are rounded away from zero.
- **See nothing that you did not ask for.** A note explains only what changes the meaning of a number. The number of
  missing values is a statistic, `"missing"`.
- **Change the look in the same chain**: titles, footnotes, borders, paper. [All steps](reference/table/look.md). They are
  those of the package [`tabreport`](https://vthanik.github.io/tabreport/).
- **Save to PDF, Word, RTF and Excel in one line**: `.save("t.pdf", "t.docx", "t.rtf", "t.xlsx")`. [Files](guide/files.md).

### Figures

- **36 kinds of figures**, from survival curves and forest plots to patient profiles. [All figures](guide/figures.md).
- **The function decides the numbers, and a step changes the look.** Each part of a figure has a step with its name, such
  as `.x_axis(ticks="every 6")`, `.legend("upper right")` or `.group("Placebo", color="gray")`. [The names of the
  parts](guide/figures/layout.md).
- **Your own numbers**: `ts.plot.Figure(data, x="week", by="arm")` draws lines, points, bars and rows of text.
- **The same words as in a table**: `.add_comparison("hazard ratio (ci)", "p-value", to="Placebo")`, `.title()`,
  `.add_footnote()`, `.precision(p=".4f")`, `.theme("journal")` and `.save()`.
- **Several figures in one picture**, with letters and one legend: [`ts.plot.combine`](guide/figures/combine.md).
- **Nothing is cut or covered without a word.** If a figure is too small, the error says which size it needs. A warning
  names the line of your program.
- **The numbers of a figure**: `.numbers` has what is drawn, and `.results` the statistics, not rounded.

### Statistics without a table

- **Every method is also a function** in [`ts.stat`](reference/stat.md), for one number or one test.
- **`ts.stat.find("PROC FREQ")`** finds a method by its name in SAS or R, or by a question in plain words.
  [SAS and R equivalents](guide/names.md#the-numbers-behind-a-table).
- **Check how well a model fits** with the numbers in `fit.more`: variance inflation, sums of squares, the area under the
  ROC curve, and the test of Hosmer and Lemeshow. [Models](reference/stat/models.md).

### Look at your data first

- **[`ts.describe`](reference/describe.md)** shows each column in the way that fits it, and starts with values that may be
  wrong: one word in two spellings, a date that does not exist, text among numbers.
- **[Check study data](guide/check-data.md)**: late dates, records entered twice, absent visits, two versions of a file,
  in pandas and in Polars.

### Help

- **Examples to copy**, each with its PDF, Word, RTF and Excel file. [Examples](examples/index.md).
- **[Which table do I need?](guide/which-table.md)** leads from the table that you want to its words.
- **Programs that run without a download.** They read [the example data](data.md) from this website.
- **A skill for AI assistants** such as Claude Code, Codex and Cursor. [How to install it, with prompts to
  copy](skill.md). [llms.txt](https://vthanik.github.io/tabsummary/llms.txt) lists all pages.

### Corrected numbers

The package has been public since 29 December 2026. If you made one of these tables with the first version, make it
again:

- **Percentages based on a class.** If `levels` joined values or had ranges such as `">=60, <70"`, the 100 % counted too
  few subjects, and the percentage was too high. This concerned only tables with a column of the subjects as 100 %.
- **Visits without a time point**, such as baseline, lost all their rows if the time points were a second heading.
- **Event rates of some of the subjects**, for example of the women, used the time at risk of the whole treatment.
- **The p-value beside a ratio of geometric means** came from the original values, and the interval from the logarithms.
  Both use the logarithms.
- **Dunnett and Tukey corrections** beside a Wilcoxon test gave the p-value of a test of means. They stop with an error.
- **`ties="exact"` in a Cox model** is the exact method of SAS. What `"exact"` means in R is `ties="discrete"`. Check
  which of the two your analysis plan means.
- **MMRM with Satterthwaite degrees of freedom**: the test of a predictor with several degrees of freedom used another
  reference level than SAS. In our example the p-value was 0.2003 and is 0.2021. Means and differences were right.
- **Cumulative incidence**: the standard error was wrong by up to 0.0017 if two types of event occurred at the same time.
