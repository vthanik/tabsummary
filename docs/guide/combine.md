# Several parts in one table, several tables in one file

Three needs look alike and have different answers:

| You want | Use |
|---|---|
| One table with several parts, for example baseline data and adverse events under the same columns | `add_part` |
| One file with several tables, each on its own page | `tr.Report([...])` |
| Several tables or figures together on one page | `tr.one_page([...])` |

```python
import pandas as pd
import tabreport as tr
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
advs = pd.read_csv("data/advs.csv")

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={
        "TRT01A": ["Placebo", "Low Dose", "High Dose"],
        "SEX": {"Women": "F", "Men": "M"},
    },
    labels={
        "AGE": "Age (years)",
        "SEX": "Sex",
        "AVAL": "Value",
        "AEDECOD": "Preferred term",
    },
)
```

## Divide a table into parts

`add_part` starts a part and prints its heading. All rows that you add after it belong to this part, until
the next `add_part`:

```python
(
    safety.table()
    .add_part("Baseline")
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
    .add_part("End of study")
    .add_count("EOSSTT", label="")
)
```

`label=""` leaves out the heading of the column, because the heading of the part already says it.

## Give a part its own data

A part can take its rows from another data set. Name the data in `data`, and in `where` which rows count. The
columns of the table and N stay the same, because both come from `safety`:

```python
both = (
    safety.table()
    .add_part("Baseline")
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
    .add_part(
        "Systolic blood pressure at week 24",
        data=advs,
        where={"PARAMCD": "SYSBP", "AVISIT": "Week 24"},
    )
    .add_summary("AVAL", stats=["n", "mean (sd)"])
    .add_part("Adverse events", data=adae, where={"TRTEMFL": "Y"})
    .add_count(label="Any adverse event")
    .add_count("AEDECOD", at_least="15%", sort="frequency")
)
both
```

A part with its own data starts without the `where` of the table, so write its condition in the part itself. If the
table has a filter and the data of the part have this column too, the part needs a `where`, or the table stops.
`where={}` counts all rows.

## Give a part its own sections

`sections` of a part makes a block for each value of a column. Here only the vital signs have blocks:

```python
(
    safety.table()
    .add_part("Baseline")
    .add_summary("AGE", stats="mean (sd)")
    .add_part(
        "Vital signs at week 24",
        data=advs,
        where={"AVISIT": "Week 24"},
        sections="PARAM",
    )
    .add_summary("AVAL", stats=["n", "mean (sd)"])
)
```

`per_subject` works in the same way. It lets one part count the lowest value of each subject and the next
part the highest: see [Low and high values](shift.md#low-and-high-values).

## Change all parts or one

Steps for the look and the decimals hold for the whole table, wherever you write them. `rows` limits a step
to some rows, by their printed text. You can leave out the statistic behind it, here `, n (%)`:

```python
both.precision(percent=".0f").cells(rows="Any adverse event", bold=True)
```

## Put several tables into one file

Give a list to `tr.Report`. Each table starts on a new page, and the page numbers continue:

```{.python .pages}
people = (
    safety.table()
    .add_summary("AGE")
    .add_count("SEX")
    .title("Table 1", "Age and sex", "Safety population")
)
events = (
    safety.table(adae, where={"TRTEMFL": "Y"})
    .add_count("AEDECOD", at_least="10%", sort="frequency")
    .title("Table 2", "Frequent adverse events", "Safety population")
)

report = tr.Report([people, events]).page_header(right="Page {page} of {pages}")
report.save("tables.pdf", "tables.docx", "tables.rtf", "tables.xlsx")
report
```

Each table keeps its own title and footnotes. The steps that you write on the report, such as
`page_header`, hold for all of them. In Excel, each table has a sheet.

The list also takes figures and your own data frames. [The complete example](../examples/several-outputs.md)
has two tables and a figure.

To print the same table once for each value of a column, for example for women and for men, you do not need a
list. Use `pages="SEX"`: [one page for each value](files.md#one-page-for-each-value-in-one-document).

## Put tables beside each other

`tr.one_page` puts everything on one page, from top to bottom. A list inside the list stands side by side:

```{.python .pages}
by_treatment = safety.table().add_summary("AGE", stats="mean (sd)").add_count("SEX")
by_sex = (
    ts.table(
        adsl,
        id="USUBJID",
        where={"SAFFL": "Y"},
        columns="SEX",
        levels={"SEX": {"Women": "F", "Men": "M"}},
        labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"},
    )
    .add_summary("AGE", "WEIGHTBL", stats="mean (sd)")
)
(
    tr.one_page([[by_treatment.title("By treatment"), by_sex.title("By sex")]])
    .title("Table 3", "Two views of the same people")
)
```

More often it is used for [a figure with the table below it](../examples/figure-with-table.md). If the parts do
not fit on one page, `tr.one_page` stops with a message.

## Create a table from existing results

Results of another program can stand in a part or in a table of their own. `add_numbers` prints them and
calculates nothing: see [Numbers that you calculated elsewhere](numbers.md#print-numbers-that-you-calculated-elsewhere).

## All arguments

- [`add_part`](../reference/table/add_part.md)
- [`add_numbers`](../reference/table/add_numbers.md)
