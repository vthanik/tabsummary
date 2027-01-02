# Get to know your data

You have a new file. What is in it, what is missing, and does anything look wrong? One line answers this:

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
ts.describe(births)
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

You do not have to name a variable. Each variable has its own few lines, in the order of your data.

| Word | Meaning |
|---|---|
| missing | The cell is empty |
| distinct | How many different values the variable has |
| mean (SD) | The average, and how far the values spread around it |
| median | Half of the values are below it, half above |
| Q1, Q3 | A quarter of the values is below Q1, a quarter above Q3 |

## Read the first line

The first line counts the rows, the duplicate rows and, if values are missing, the complete rows. A duplicate row is the
same as an earlier row in every variable. A complete row has no missing value. After `unique` stand the variables that
are different in every row, such as a patient number. Compare it with what you expect: 189 mothers should be 189 rows.

If a value looks wrong, a list with the title "Look at" follows.
[What it finds](../reference/describe.md#look-at-values-that-may-be-wrong).

The list also says where mean (SD) is not a fair summary: a skewed variable, more than one peak, or values far away from
the others. Here only the weight of the mothers is skewed, so a table should show its median and quartiles.
[How it decides](../reference/describe.md#look-at-is-mean-sd-a-fair-summary).

## Find missing values

`.frame` has the same numbers as a data frame. Here the variables with the most missing values come first:

=== "pandas"

    ```python
    lung = pd.read_csv("data/lung.csv")
    found = ts.describe(lung).frame.sort_values("missing", ascending=False)
    found[["column", "missing", "missing_percent"]].head(3)
    ```

=== "Polars"

    ```python
    lung = pl.read_csv("data/lung.csv")
    found = ts.describe(lung).frame.sort("missing", descending=True)
    found.select("column", "missing", "missing_percent").head(3)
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
    lung.filter(pl.col("ecog").is_null())
    ```

## Look at one variable

Name the variable. For text, you see every value with its count:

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
    births["race"].value_counts(sort=True)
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
    births.group_by("smokes").agg(
        pl.col("birth_weight").count().alias("count"),
        pl.col("birth_weight").median().alias("median"),
    ).sort("smokes")
    ```

## Use the counts in your code

`.counts` has one row for each value, not rounded:

```python
ts.describe(births, "race").counts
```

## Save it as a file

```{.python .skip}
ts.describe(births).save("overview.xlsx")
```

The file has counts of 1 and the smallest and the largest value, so it is not anonymous. Check it before you give it to
others. Only ids and free text are left out: [what the file shows](../reference/describe.md#save-a-file-for-others).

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
