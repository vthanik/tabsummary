# One look for all tables

Every team has its rules: one decimal for a mean, `NA` in place of `NE`, four decimals for a
p-value. Write them once, as a function that gets a table and gives it back. `.pipe()` puts it into
the chain.

```python
import pandas as pd
import tabular_summary as ts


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

## Say it once for a whole study

`subject_data` has the same steps. Every table that you make from it starts with them:

```python
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"},
    labels={"AGE": "Age (years)", "BMIBL": "BMI", "SEX": "Sex", "WEIGHTBL": "Weight (kg)"},
).pipe(house_style)

safety.summary(["AGE"])
```

## Change one table

The last step wins, and it changes only what you name:

```python
safety.summary(["BMIBL", "WEIGHTBL"]).stats({"WEIGHTBL": "median (q1, q3)"})
```

`BMI` keeps the four rows of the house style. Only the weight has other rows.

## Change words, headings and empty lines

`.texts()` changes any words that you see. Write it as the last step:

```python
safety.summary(["AGE", "SEX"]).texts({"Mean (SD)": "Average (SD)", "F": "Female", "M": "Male"})
```

`.headings("column")` puts the headings beside the rows and not above them. `.blank_lines()` puts an
empty line between the groups:

```python
advs = pd.read_csv("data/advs.csv")
vitals = safety.over_time(
    advs, "AVAL", time="AVISIT", within="PARAM",
    where={"PARAMCD": ["SYSBP", "PULSE"], "AVISIT": ["Baseline", "Week 8"]},
).stats(["n", "mean (sd)"])

vitals.headings("column").blank_lines()
```

More about them: [`Result.texts`](../reference/texts.md), [`Result.headings`](../reference/headings.md)
and [`Result.blank_lines`](../reference/blank_lines.md).

## Keep it in one file

Put the function in a file, for example `house.py`, and everybody in the team imports it:

```{.python .skip}
from house import house_style
```

## The look of the page

Fonts, lines and page numbers belong to `tabular-report`. Its reports have the same `.pipe()`, so
your file can hold two functions: one for the numbers and one for the page.

```python
import tabular_report as tr


def house_page(report):
    return report.page(
        font="Arial", font_size=9, page_header={"right": "Page {page} of {npages}"}
    )


tr.Report(safety.summary(["AGE"])).pipe(house_page).title("Table 1", "Age")
```
