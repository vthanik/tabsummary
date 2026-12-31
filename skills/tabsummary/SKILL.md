---
name: tabsummary
description: >
  Make summary tables, statistics and figures for clinical trials and journal articles in Python with
  tabsummary. Use it for baseline characteristics ("Table 1"), demographics, adverse events by class,
  term, grade or severity, laboratory and vital signs by visit, shift tables, survival and hazard ratios,
  regression and MMRM tables, p-values, and figures such as Kaplan-Meier, forest, waterfall and swimmer
  plots, from pandas or Polars data. Also use it for ADaM or SDTM data (adsl, adae, adlb, adtte), or when
  existing code imports tabsummary. To lay out a finished table on PDF, Word or RTF pages, use the
  tabreport skill as well.
license: MIT
compatibility: Python 3.11 or later, with pandas or Polars
---

# tabsummary

`import tabsummary as ts`. One call takes a data frame and gives a finished table: it calculates the numbers,
runs the tests and writes notes that name the methods. The default methods follow SAS.

The package is new. Do not guess a parameter from another library: look it up in this skill, or run
`python -c "import tabsummary as ts; help(ts.counts)"`. The help has every parameter with its default. The
website has examples of each one: <https://vthanik.github.io/tabsummary/reference/counts.html>, with the name of
the function in the address.

## Install

It is not on PyPI, and `pip install tabsummary` does not work. Install it from GitHub:

```bash
pip install git+https://github.com/vthanik/tabsummary pandas
```

## Workflow

1. **Look at the data**: `ts.describe(data)`, then read its "Look at" list. What does one row stand for, which columns hold the subject, the
   group and the values, and what is missing?
2. **Find the data set with one row for each subject** (`adsl`, `dm`). N comes from there. A subject without an
   event has no row in the events, so N can never come from the events.
3. **Choose the function** from the table below, and read `references/tables.md` or `references/figures.md` for a
   program to start from.
4. **Run it, print the table and read its notes.** `print(table)` shows the table as text, with the
   excluded subjects, the denominators and the methods. The conditions of `where` are not in the notes: put them
   in the title or a footnote.
5. **Check two numbers with plain pandas**, one N and one count.
6. **Save it** with `tabreport`, or give the printed table in the answer.

## Which function

| The user wants | Write |
|---|---|
| A look at new data | `ts.describe(data)`; one column in full `ts.describe(data, "race")`; by group `ts.describe(data, "race", by="sex")` |
| The numbers of that look as a data frame | `ts.describe(data).frame` (statistics), `.counts` (every value) |
| Age, sex, baseline characteristics | `.summary(columns)` |
| Adverse events, medications, any count of subjects with an event | `.counts(events, columns)` |
| Values at each visit, change from baseline | `.over_time(data, columns, time=)` |
| Shift from baseline, one category against another | `.crosstab(data, rows=, columns=)` |
| Time to an event | `.survival(data, time=, event=)` |
| Regression, adjusted means, MMRM | `.model(data, kind=, predictors=)` |
| Each single value in a grid | `ts.listing(data, value, rows=, columns=)` |
| Several tables as one | `ts.combine({"Heading": table, ...})` |
| A table from numbers that exist already | `ts.from_numbers(data, rows=)` |
| One statistic | `ts.stat.t_test(...)`, `ts.stat.find("hazard")` lists the names |
| A figure | `.plot.means(...)`, or `table.plot()` for the figure of a table |

Each function with a dot is called on the subjects of a study (next part). For one data frame without a study,
call it on `ts`: `ts.summary(data, columns, by="group")`.

## Define the subjects once

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")  # one row for each subject
adae = pd.read_csv("data/adae.csv")  # one row for each adverse event

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)

print(safety.summary({"AGE": "Age (years)", "SEX": "Sex"}))
print(
    safety.counts(
        adae,
        {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
        where={"TRTEMFL": "Y"},
        top_rows={"Any adverse event": "any"},
        at_least="5%",
    )
)
```

- `by` names the column of the **subjects**, also if the events call it `TRTA`. No merge is needed.
- If the group is only in the other data set, merge it into the subjects first, one row for each subject.
- `total=True` adds a column for all subjects.

## The same words everywhere

| Word | What to give |
|---|---|
| columns | A list, `["AGE", "SEX"]`, or a dictionary with labels, `{"AGE": "Age (years)"}` |
| `where` | A dictionary: `{"SAFFL": "Y"}`, `{"AVISIT": ["Week 8", "Week 16"]}`, `{"AGE": ">=65"}`, `{"TRTSDT": ">=2024-03-04"}`, `{"CLOCK": ">=2024-03-04 08:30"}`, `{"TIME": ">=08:30, <12:00"}`. `None` as a value means missing |
| `levels` | Order and names: `{"SEX": {"Women": "F", "Men": "M"}}`. **The new label first, then the value in the data** |
| `within` | A heading above the rows, or one block for each value: `within="PARAM"` |
| `flags` | A row for a condition: `{"65 or older": {"AGE": ">=65"}}` |
| `by` | A column, or two: `by=["TRT01A", "SEX"]` puts the sexes below each treatment |
| `at_least` | `"5%"` in any group, or a number of subjects. It is a rule for the last column, the terms: a class of 14% is missing if none of its terms has 5%. `others="Other"` keeps it |
| `sort` | A group, `sort="High Dose"`: the most frequent in this group first. `ascending=True` turns it around |
| `labels` | Labels for columns that are named elsewhere |

`by`, `where`, `levels` and column names are strings from the data. They are case-sensitive.

## Change the finished table

Each method gives a new table. Write them in one chain, or keep the result with `table = table....`.

```python
table = (
    safety.summary({"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"})
    .stats({"AGE": "mean (sd)", "WEIGHTBL": ["median (q1, q3)", "min, max"]})
    .precision(sd="data+1", percent=".0%", p=".3f")
    .p_values()
)
print(table)
```

- **`.stats()` says what a cell shows**, written as it should look: `"mean (sd)"`, `"n/N (%)"`, `"mean (ci)"`.
  One string stands beside the label, a list makes one row for each. For categories: `.stats(categories="n (%)")`.
- **`.precision()` sets the decimals**: `mean=".1f"`, `sd="data+1"`, `percent=".0%"`.
- **`.compare("Placebo")` adds differences or ratios** with their interval, `.p_values()` adds tests. For a
  survival table, `.compare("Placebo")` gives the hazard ratio. Name another measure as the second word:
  `.compare("Placebo", "risk ratio (ci)")`, `"odds ratio (ci)"`, `"standardized difference"`.
- `.headings()`, `.blank_lines()`, `.texts()`, `.show_n()` change the look. Do not edit the numbers.
- Decimal comma: `.texts(decimal_mark=",")`. No p-value for one column: `.p_values({"SEX": False})`.

## Take numbers out

`table.numbers` is a data frame with every number, not rounded. `table.cell("Sex, F", "Placebo")` gives one cell
as text. `table.notes` lists the notes, and `table.frame` is the table as printed.

## Save it

```python
import tabreport as tr

tr.Report(table).title("Table 14.1.1", "Baseline characteristics", "Safety population").save(
    "table.pdf", "table.docx", "table.rtf"
)
```

`tabreport` is installed together with this package. Its skill explains page breaks, notes and fonts.

## Decisions that belong to the user

Take these from the analysis plan or the request. If they are not there, choose the usual one, and **say in the
answer what you chose**:

- The population (`SAFFL`, `ITTFL`, `EFFFL`), and the treatment that was planned (`TRT01P`, for efficacy) or
  received (`TRT01A`, for safety).
- Which adverse events count. For a safety table these are usually the treatment-emergent ones, `TRTEMFL == "Y"`.
  "Related to the drug" can have several values in the data: print them, and say which ones you counted.
- The test, the covariates and the reference group. Do not try several tests and report the smallest p-value.
- What a missing value means.

Never send rows of patient data to a website or another service. The package works on this computer.

## Common mistakes

| Mistake | Correct |
|---|---|
| `ts.counts(adae, ...)` without the subjects | `safety.counts(adae, ...)`, or `out_of=adsl` |
| `levels={"SEX": {"F": "Women"}}` | `levels={"SEX": {"Women": "F"}}` |
| `.stats("mean (std)")` | `"mean (sd)"` |
| `event="CNSR"` for a survival table | `event={"CNSR": 0}`: the value that means the event happened |
| A percentage of all subjects for a measurement that some never had | `percent_of="PARAMCD"`: only subjects with a value count. See "A value above a limit" in `references/tables.md` |
| Counting rows with `value_counts()` for "n (%)" | `.counts()` counts each subject once |
| Calculating a percentage by hand to add a row | `flags`, `top_rows` or `ts.combine` |
| Hiding a warning | Read it: it says what is wrong with the table |

An error names the parameter and what to write instead. Correct the call; do not calculate the table with
pandas in its place.

## References

| File | Read it for |
|---|---|
| `references/tables.md` | A program for each usual table |
| `references/figures.md` | Which figure, and a program for the usual ones |
| <https://vthanik.github.io/tabsummary/guide/which-table.html> | All tables and figures, with a link to an example |
