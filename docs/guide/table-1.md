---
description: Create the Table 1 of a journal article in Python, with means, percentages, missing values and p-values, from a pandas or Polars data frame, and save it as a Word, PDF, RTF or Excel file.
---

# Table 1 in Python

Table 1 of an article describes the people in a study: their age, sex and other characteristics, with one column for
each group. This page makes one from start to finish.

Your data need one row for each person. The example has 228 patients with lung cancer.

## Start with the groups and the rows

`ts.table` starts a table from one data frame. `id` names the variable with the person (the package calls a person a
subject), and `columns` the variable with
the groups. Then add the rows:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
patients = ts.table(
    lung,
    id="patient",
    columns="sex",
    labels={
        "age": "Age (years)",
        "ecog": "ECOG score",
        "weight_loss": "Weight loss (pounds)",
    },
)
patients.add_summary("age", "weight_loss").add_count("ecog")
```

- `add_summary` describes numbers. `add_count` counts the persons with each value. The ECOG score is a grade that is
  stored as a number, so it is counted here.
- `labels` holds the text to print for each variable.
- If no variable names the person, write `one_row_per_subject=True`: each row is then one person.

To see all variables of the data at once, write one step:

```python
patients.add_all(categorical=["ecog", "died"], stats="mean (sd)")
```

It counts the variables of `categorical` and summarizes the other numbers. Without `categorical` it decides itself:
texts and numbers with two values at most are counted. [How it decides](../reference/table/add_all.md#what-is-printed).

## Choose the statistics

Most journals want one line for each number: the mean with its standard deviation, or the median with the quartiles
if the values are skewed. `total=True` adds a column for all patients:

```python
table = (
    ts.table(
        lung,
        id="patient",
        columns="sex",
        total=True,
        labels={
            "age": "Age (years)",
            "ecog": "ECOG score",
            "weight_loss": "Weight loss (pounds)",
        },
    )
    .add_summary("age", stats="mean (sd)")
    .add_summary("weight_loss", stats="median (q1, q3)")
    .add_count("ecog")
    .precision(percent=".0%")
)
table
```

In a count such as the ECOG score, the patients without a value get a row "Missing". For a number, such as the weight
loss, the table says nothing about them unless you ask: `stats=["median (q1, q3)", "missing"]`. The STROBE guideline for
observational studies wants the number of missing values for each characteristic. `.add_missing()` prints it in a column
of its own, for all patients together, and the row "Missing" is then left out:

```python
table.add_missing()
```

[What the column counts](../reference/table/add_missing.md#what-is-counted).

Some journals print the values beside the name of the variable, in a second column. `layout="tabular"` does this:

```python
(
    ts.table(lung, id="patient", columns="sex", layout="tabular")
    .add_summary("age", stats="mean (sd)")
    .add_count("ecog")
    .row_labels(header=["Variable", "Level"])
)
```

[The table of a published article](../examples/table-one-article.md) has both columns.

## P-values

```python
table.add_comparison("p-value")
```

The test follows the statistic: means get a t test, medians a Wilcoxon test, and counts a chi-square test. With three
or more groups, means get an analysis of variance and medians a Kruskal-Wallis test. A note names each test. To choose
another test for one row, name the variable:

```python
table.add_comparison("p-value", tests={"ecog": "fisher"})
```

In a randomized trial, leave the p-values out. The groups differ by chance alone, so there is nothing to test, and
the CONSORT guideline advises against it. A standardized difference shows the size of a difference without a test:

```python
table.add_comparison("standardized difference", reference="Women")
```

[Compare groups](compare.md) has all comparisons and tests.

## Give it a title, a look and a file

`.theme("journal")` sets the lines and the font of a journal article:

```python
(
    table.add_comparison("p-value")
    .theme("journal")
    .title("Table 1", "Characteristics of the patients")
    .save("table-1.docx", "table-1.pdf", "table-1.rtf", "table-1.xlsx")
)
```

The Word file holds a real table that you and the journal can edit.

## Next steps

- [Tables for an article](article.md): the flow diagram, the outcomes, the harms and the subgroups
- [Describe groups of subjects](describe.md): conditions such as "65 or older", another 100%, statistics in columns
- [Compare groups](compare.md): differences with confidence intervals
- [Change the look](style.md): lines, fonts, labels and pages
- [A finished example](../examples/table-one-journal.md) for an article, and [one from a clinical
  trial](../examples/demographics.md)
