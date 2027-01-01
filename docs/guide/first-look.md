# Get to know your data

You have a new file. What is in it, what is missing, and does anything look wrong? One line answers this:

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
ts.describe(births)
```

You do not have to name a column. Each column has its own few lines, in the order of your data.

| Word | Meaning |
|---|---|
| missing | The cell is empty |
| distinct | How many different values the column has |
| mean (SD) | The average, and how far the values spread around it |
| median | Half of the values are below it, half above |
| Q1, Q3 | A quarter of the values is below Q1, a quarter above Q3 |

## Read the first line

The first line counts the rows, the duplicate rows and the complete rows. A duplicate row is the same as an earlier row
in every column. A complete row has no missing value. After `unique` stand the columns that are different in every row,
such as a patient number. Compare it with what you expect: 189 mothers should be 189 rows.

If a value looks wrong, a list with the title "Look at" follows.
[What it finds](../reference/describe.md#look-at-values-that-may-be-wrong).

## Find missing values

`.frame` has the same numbers as a data frame. Here the columns with the most missing values come first:

```python
lung = pd.read_csv("data/lung.csv")
found = ts.describe(lung).frame.sort_values("missing", ascending=False)
found[["column", "missing", "missing_percent"]].head(3)
```

Do men or women lack more values? Add `by`:

```python
ts.describe(lung, "meal_calories", by="sex")
```

To see the rows, you do not need a package for tables:

=== "pandas"

    ```python
    lung[lung["ecog"].isna()]
    ```

=== "Polars"

    ```python
    import polars as pl

    lung_pl = pl.read_csv("data/lung.csv")
    lung_pl.filter(pl.col("ecog").is_null())
    ```

## Look at one column

Name the column. For text, you see every value with its count:

```python
ts.describe(births, "race")
```

The cumulative percent adds up the lines: 86.2% of the mothers are White or Other.

For numbers, you see all statistics. The lowest and the highest values show typing errors, such as a weight in grams among
weights in kilograms:

```python
ts.describe(births, "birth_weight")
```

If you only need the counts, pandas and Polars have them too:

=== "pandas"

    ```python
    births["race"].value_counts(dropna=False)
    ```

=== "Polars"

    ```python
    births_pl = pl.read_csv("data/births.csv")
    births_pl["race"].value_counts(sort=True)
    ```

## Compare groups

```python
ts.describe(births, "birth_weight", by="smokes")
```

The histograms have the same scale, so you can compare them line by line. For text, the groups are side by side, and
each group is 100%:

```python
ts.describe(births, "race", by="smokes")
```

Rows without a group are not dropped. They are the group `(missing)`.

For one or two statistics of your own choice, use your library:

=== "pandas"

    ```python
    births.groupby("smokes", dropna=False)["birth_weight"].agg(["count", "median"])
    ```

=== "Polars"

    ```python
    births_pl.group_by("smokes").agg(
        pl.col("birth_weight").count().alias("count"),
        pl.col("birth_weight").median().alias("median"),
    ).sort("smokes")
    ```

## Use the counts in your code

`.counts` has one row for each value, not rounded:

```python
ts.describe(births, "race").counts
```

## Which function counts what

| You want to count | Use |
|---|---|
| Rows, missing values, different values | `ts.describe` |
| Subjects, each counted once | [`.add_count`](../reference/table/add_count.md) in a table, statistic `n` |
| Events, every row | [`.add_count`](../reference/table/add_count.md) in a table, statistic `events` |

## Next step

- [Check study data](check-data.md): records entered twice, an end before the start, a visit that is absent.
- [Describe groups of subjects](describe.md): the table for a report or an article, with p-values if you want them.

All details: [`ts.describe`](../reference/describe.md).
