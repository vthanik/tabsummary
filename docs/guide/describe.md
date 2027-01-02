# Describe groups of subjects

This page shows the table of baseline characteristics, as in an article or a clinical trial, from the simplest form
to special layouts. The data need one row for each subject. For a quick check of data that you do not know yet, use
[`ts.describe`](first-look.md).

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
patients = ts.subject_data(
    lung,
    id="patient",
    by="sex",
    labels={"age": "Age (years)", "ecog": "ECOG score", "weight_loss": "Weight loss"},
)
patients.table().add_summary("age").add_count("ecog")
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

- `add_summary` describes a numeric variable, and `add_count` counts the subjects with each value. You choose the one
  that fits: the ECOG score is a grade, so it is counted although it is stored as a number.
- For a single table you can also write `ts.table(lung, id="patient", columns="sex")`. With `ts.subject_data`, all
  tables of a study count the [same subjects](subjects.md).

## Count a condition

A row can count a condition. In `rows`, write the text of the row and then its condition. Several rows stand in one
step:

```python
(
    patients.table()
    .add_summary("age", stats="mean (sd)")
    .add_count(
        rows={
            "65 or older": {"age": ">=65"},
            "65 or older, ECOG 2 or more": {"age": ">=65", "ecog": ">=2"},
        }
    )
)
```

Variables of yes and no, such as a medical history, stand in a list. Each gets one row that counts the yes, and
`sort="frequency"` puts the most frequent one first:

```python
mothers = ts.table(
    pd.read_csv("data/births.csv"),
    id="mother",
    columns="race",
    labels={"low_weight": "Low birth weight", "smokes": "Smoker"},
)
mothers.add_count(rows=["low_weight", "smokes"], yes="yes", sort="frequency")
```

`Y`, `1` and `True` need no `yes=`. The conditions are written as in `where`. [Select rows with `where`](order.md#select-rows-with-where) shows every type.

## Choose what 100% is

100% is N, all subjects in the column, unless you write something else in `denominator`:

| Value | 100% is |
|---|---|
| Nothing | N, all subjects in the column. The row "Missing" has a percent too |
| `denominator="with_value"` | The subjects with a value |
| `denominator="row_total"` | The total of the row over all columns |
| `denominator="with_record"` | The subjects with a record, for example those who came to the visit |
| `denominator_by="stage"`, a variable | The subjects with the same value of this variable |

```python
patients.table().add_count("ecog", denominator="with_value")
```

Write it in `.table()` for all rows, or in one step for its rows only. If 100% is not N, a
note below the table says what it is, and `stats="n/N (%)"` prints the number in the cells.

## Show the missing values

If a count has missing values, they get a row "Missing" at the end. Missing numbers are not counted unless you ask for
them with the statistic `missing`. The STROBE guideline for observational studies asks for these counts:

```python
patients.table().add_summary("weight_loss", stats=["mean (sd)", "missing"])
```

`.cells(rows="Missing", visible=False)` takes a row away. Then say in a footnote how many values are missing.

## Repeat the rows for each category

`row_groups` makes a row group for each value of a variable. N is counted again in each row group:

```python
births = pd.read_csv("data/births.csv")
mothers = ts.subject_data(
    births,
    id="mother",
    by="smokes",
    levels={"smokes": {"Smoker": "yes", "Not a smoker": "no"}},
    labels={"birth_weight": "Birth weight (g)", "race": "Race"},
)
mothers.table(row_groups="race").add_summary("birth_weight", stats=["n", "mean (sd)"])
```

`pages="race"` starts a page for each value instead, see [One page for each
value](subjects.md#one-page-for-each-value). `subgroups="race"` prints all subjects first and then the values, see
[Subgroups](subgroups.md).

## Show the statistics in columns

`stats_in_columns=True` puts them beside each other:

```python
mothers.table(row_groups="race", stats_in_columns=True).add_summary(
    "birth_weight", stats=["n", "mean", "sd", "median", "min", "max"]
)
```

The statistics stand below each group of `by`. To have the statistics alone in the columns, put the group into
`row_groups`.

## Questions with the same answers

In a questionnaire, all questions often have the same answers. Turn the data so that each answer has its own row, and
put the answers in the columns:

```python
answers = pd.DataFrame({
    "person": [1, 2, 3, 4, 5, 6],
    "The leaflet was clear": ["Agree", "Agree", "Neutral", "Agree", "Disagree", "Agree"],
    "I would come again": ["Agree", "Neutral", "Neutral", "Agree", "Agree", "Disagree"],
})
```

=== "pandas"

    ```python
    long = answers.melt(id_vars="person", var_name="question", value_name="answer")
    ```

=== "Polars"

    ```python
    long = answers.unpivot(index="person", variable_name="question", value_name="answer")
    ```

```python
ts.table(
    long,
    id="person",
    columns="answer",
    levels={"answer": ["Agree", "Neutral", "Disagree"]},
    labels={"question": "Question"},
).add_count("question")
```

## Frequencies and cumulative percentages

A frequency table shows how often each value occurs. It has up to four statistics:

| Statistic | Meaning |
|---|---|
| `n` | Number of subjects in the row |
| `%` | Percent of subjects in the row |
| `cumulative n` | Number of subjects in the row and all rows above it |
| `cumulative %` | The same as a percent. The last row is 100 |

```python
frequency = ["n", "%", "cumulative n", "cumulative %"]
patients.table(stats_in_columns=True, denominator="with_value").add_count(
    "ecog", stats=frequency
)
```

The third row shows that 99.6% of the patients have a score of 2 or less.

Categories such as race or a reason have no natural order. `sort="frequency"` starts with the most frequent one, so
the cumulative percent shows how much the first rows cover:

```python
adsl = pd.read_csv("data/adsl.csv")
trial = ts.subject_data(
    adsl, id="USUBJID", labels={"DCSREAS": "Reason for discontinuation"}
)
trial.table(stats_in_columns=True, denominator="with_value").add_count(
    "DCSREAS", stats=frequency, sort="frequency"
)
```

To put rare values in one row, name them in `levels`, for example
`{"Other reasons": ["Death", "Lost to follow-up"]}`. [Combine two values](order.md#combine-two-values)

## Correlations between measurements

`ts.correlations` shows how strongly each pair of numeric variables is related, from -1 to 1. 0 means no relation. Name
the variables in a list. Each column header is the number of a row: column 2 is the
variable of row 2:

```python
names = {
    "age": "Age",
    "weight_loss": "Weight loss",
    "meal_calories": "Calories at meals",
}
ts.correlations(
    lung, ["age", "weight_loss", "meal_calories"], stats="r (ci)", labels=names
)
```

Each pair uses the patients who have both values, so the number of patients can differ between the pairs. The note
says so. For a 90% interval, write `"r (90% ci)"`.

The correlation of Pearson, used here, measures how close the points are to a straight line. For skewed values, use
ranks with `method="spearman"`. More options are in [`ts.correlations`](../reference/correlations.md), and
[Correlations](../examples/correlations.md) is a finished example.

## Reference

[`ts.table`](../reference/table.md), [`.add_summary`](../reference/table/add_summary.md),
[`.add_count`](../reference/table/add_count.md) and [`ts.correlations`](../reference/correlations.md)
