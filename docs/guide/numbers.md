# Take the numbers out

A table is not a picture. Everything in it can be taken out: one cell for a sentence, all numbers
without rounding, or the people behind a count.

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
table = ts.summary(
    lung,
    {"age": "Age (years)", "ecog": "ECOG score"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
).p_values()
table
```

## One cell, for a sentence

Write the name of the row and of the group:

```python
f"The men were {table.cell('Mean (SD)', 'Men')} years old."
```

So the text of your article changes with the data, and nobody copies a number by hand.

Use the names that you gave. If the table says "Age (years), mean (SD)", then `"Age (years)"` is
enough. If two rows have the same name, put the row above in front, with `>`:

```python
table.cell("Age (years) > Median", "Men")
```

## The people behind a cell

The rows have the same names here:

```python
table.rows_behind("ECOG score > 3", "Men")
```

## All numbers, not rounded

```python
table.numbers[["column", "level", "group", "statistic", "value", "text"]].head(8)
```

One row for each number: `value` is exact, and `text` is what the table prints. Give this to the
person who checks your table.

## The table as a data frame

```python
table.frame.head(4)
```

`table.frame.to_csv("table-1.csv")` saves it.

## Everything inside

Some results hold more than one table fits. `.tables` prints the list:

```python
survival = ts.survival(lung, time="days", event={"died": 1}, by="sex")
survival.tables
```

```python
survival.tables["curve"].head(3)
```

If you know SAS: this list does what `ods trace on` does, and taking one is `ods output`.

## The notes

```python
table.notes
```
