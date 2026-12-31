---
description: Create the Table 1 of a journal article in Python, with means, percentages, missing values and p-values, from a pandas or Polars data frame, and save it as a Word file.
---

# Table 1 in Python

Table 1 of an article describes the people in a study: their age, sex and other characteristics, with one
column for each group. This page makes one from start to finish.

Your data need one row for each person. The example has 228 patients with lung cancer.

## Start with the columns

Name the columns to describe, with the labels to print, and the column with the groups:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
rows = {
    "age": "Age (years)",
    "ecog": "ECOG score",
    "weight_loss": "Weight loss (pounds)",
}

ts.summary(lung, rows, by="sex", levels={"ecog": [0, 1, 2, 3]})
```

`levels` is there because the ECOG score is a grade that is stored as a number. With it, the table counts
the patients with each score. Without it, you would get a mean of the scores.

## Choose the statistics

Most journals want one line for each number: the mean with its standard deviation, or the median with the
quartiles if the values are skewed. `total=True` adds a column for all patients.

```python
table = (
    ts.summary(lung, rows, by="sex", levels={"ecog": [0, 1, 2, 3]}, total=True)
    .stats({"age": "mean (sd)", "weight_loss": "median (q1, q3)", "ecog": "n (%)"})
    .precision(percent=".0%")
)
table
```

The notes below the table say how many values are missing and what 100% is. They change with the table.

## P-values

```python
table.p_values()
```

The test follows the statistic: means get a t test, medians a Wilcoxon test, and counts a chi-square test. The
note names each one. To choose another test for one column, name it. `False` leaves the p-value out:

```python
table.p_values({"ecog": "fisher", "age": False})
```

In a randomized trial, leave the p-values out. The groups differ by chance alone, so there is nothing to
test, and the CONSORT guideline advises against it. A
[standardized mean difference](compare.md) shows the size of a difference without a test.

## Save it for Word

```{.python .skip}
import tabreport as tr

report = tr.Report(table).title("Table 1. Characteristics of the patients")
report.save("table-1.docx")
```

The Word file holds a real table that you and the journal can edit. A name that ends in `.pdf` or `.rtf` gives
the other files.

## Next steps

- [Describe groups of subjects](describe.md): conditions such as "65 or older", another denominator, statistics
  in columns
- [Compare two groups](compare.md): differences with confidence intervals
- [Combine tables](combine.md): several tables below or beside each other
- [A finished example](../examples/demographics.md) from a clinical trial, as PDF, Word and RTF
