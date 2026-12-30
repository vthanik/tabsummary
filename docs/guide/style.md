# Apply a house style

Most teams have a standard format: one decimal place for a mean, four decimal places for a p-value, or
`NA` instead of `NE` for a result that cannot be calculated. Write it once, as a function that takes a
table and returns it. `.pipe()` applies the function within a method chain.

```python
import pandas as pd
import tabsummary as ts


def house_style(table):
    return (
        table.stats(["n (missing)", "mean (sd)", "median", "min - max"], no_value="NA")
        .precision(mean=".1f", sd=".2f", percent=".1f", p=".4f")
    )


adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"},
    labels={"AGE": "Age (years)", "SEX": "Sex", "WEIGHTBL": "Weight (kg)"},
)
safety.summary(["AGE", "WEIGHTBL", "SEX"]).pipe(house_style)
```

## Apply it to a whole study

The object from `subject_data` has the same methods. Every table that you create from it starts with
these settings:

```python
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"},
    labels={"AGE": "Age (years)", "BMIBL": "BMI", "SEX": "Sex", "WEIGHTBL": "Weight (kg)"},
).pipe(house_style)

safety.summary(["AGE"])
```

## Change a single table

The last call takes precedence, and it changes only what it names:

```python
safety.summary(["BMIBL", "WEIGHTBL"]).stats({"WEIGHTBL": "median (q1, q3)"})
```

The BMI keeps the four rows of the house style. Only the rows for weight are different.

## Change texts, headings and spacing

`.texts()` replaces any text in the table. Call it last:

```python
safety.summary(["AGE", "SEX"]).texts({"Mean (SD)": "Average (SD)", "F": "Female", "M": "Male"})
```

`.abbreviations()` explains abbreviations in the last footnote. Without a dictionary, it explains the
statistics, such as CI and SD. With a dictionary, it explains those of your data:

```python
safety.summary(["BMIBL"]).abbreviations({"BMI": "body mass index"})
```

`.headings("column")` shows the section headings in a column of their own instead of above the rows.
`.blank_lines()` adds an empty line between the sections. `.blank_lines(after="AVISIT")` adds one after each visit too:

```python
advs = pd.read_csv("data/advs.csv")
vitals = safety.over_time(
    advs, "AVAL", time="AVISIT", within="PARAM",
    where={"PARAMCD": ["SYSBP", "PULSE"], "AVISIT": ["Baseline", "Week 8"]},
).stats(["n", "mean (sd)"])

vitals.headings("column").blank_lines()
```

See [`Result.texts`](../reference/texts.md),
[`Result.abbreviations`](../reference/abbreviations.md), [`Result.headings`](../reference/headings.md) and
[`Result.blank_lines`](../reference/blank_lines.md).

## Share it in a module

Save the function in a module, for example `house.py`, so that the whole team can import it:

```{.python .skip}
from house import house_style
```

## Style the page

Fonts, borders and page numbers are set in `tabreport`. Its reports also have `.pipe()`, so the
module can contain two functions, one for the statistics and one for the page:

```python
import tabreport as tr


def house_page(report):
    return report.page(
        font="Arial", font_size=9, page_header={"right": "Page {page} of {npages}"}
    )


tr.Report(safety.summary(["AGE"])).pipe(house_page).title("Table 1", "Age")
```
