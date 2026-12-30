# Extract results

Every result in a table is available in Python: a single cell for a sentence, all values without
rounding, or the rows of data behind a count.

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
table = ts.summary(
    lung,
    {"age": "Age (years)", "ecog": "ECOG score"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
).p_values()
table
```

## Use a cell in a sentence

Name the row and the group:

```python
f"The men were {table.cell('Mean (SD)', 'Men')} years old."
```

The text of the article then updates with the data, and no result is copied by hand.

Use the labels as they appear in the table. For a row such as `Age (years), mean (SD)`, the text
`"Age (years)"` is enough. If two rows have the same label, put the label of the section first, followed
by `>`:

```python
table.cell("Age (years) > Median", "Men")
```

## Show the data behind a cell

`.rows_behind()` returns the rows of the data that a count is based on. The labels work in the same way:

```python
table.rows_behind("ECOG score > 3", "Men")
```

## Get all results without rounding

```python
numbers = table.numbers
men = numbers[(numbers["group"] == "Men") & numbers["statistic"].isin(["mean", "sd", "n"])]
men[["column", "level", "group", "statistic", "value", "text"]]
```

The data frame has one row per result: `value` is not rounded, and `text` is the value as printed. It is
suitable for quality control by a second programmer.

`level` is the category, here the ECOG score. It is empty for a numeric column such as `age`, which has
no categories.

## Get the table as a data frame

```python
table.frame.head(4)
```

`table.frame.to_csv("table-1.csv")` saves it as a CSV file.

## Get additional results

Some analyses produce more results than the table shows. `.tables` lists them:

```python
survival = ts.survival(lung, time="days", event={"died": 1}, by="sex")
survival.tables
```

```python
survival.tables["curve"].head(3)
```

## Get the footnotes

```python
table.notes
```
