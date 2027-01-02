# Choose the statistics

`stats` says what a cell shows. Write the cell as it should look: `"mean (sd)"`, `"median (q1, q3)"`, `"n/N (%)"`.
The number of decimal places is set separately, with [`.precision()`](precision.md).

| Term | Meaning |
|---|---|
| Numeric variable | A measurement such as age or weight. `add_summary` describes it by a mean, a median and similar statistics |
| Categorical variable | A characteristic such as sex. `add_count` gives the number and the percent of each category |
| Step | A function written after the table with a dot, such as `.add_summary(...)` |

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    labels={
        "AGE": "Age (years)",
        "WEIGHTBL": "Weight (kg)",
        "HEIGHTBL": "Height (cm)",
        "TRTDURD": "Days on treatment",
        "SEX": "Sex",
    },
)
safety.table().add_summary("AGE").add_count("SEX")
```

These are the statistics that you get without `stats`.

## Statistics for numeric variables

Each text in a list makes one row. Two statistics in one text need a sign between them: `"mean (sd)"` or
`"min, max"`, and not `"mean sd"`.

```python
safety.table().add_summary(
    "AGE", "WEIGHTBL", stats=["n", "mean (sd)", "median (q1, q3)"]
)
```

A single text gives one row for each variable:

```python
safety.table().add_summary("HEIGHTBL", "WEIGHTBL", stats="mean (sd)")
```

### One row, or a line above the rows

With a text, the label and the numbers stand in one row:

```python
safety.table().add_summary("AGE", stats="mean (sd)", label="Baseline")
```

With a list, the label has its own line, also if the list holds only one statistic:

```python
safety.table().add_summary("AGE", stats=["mean (sd)"], label="Baseline")
```

## Statistics for categorical variables

```python
safety.table().add_count("SEX", stats="n/N (%)")
```

| Text | Cell |
|---|---|
| `"n (%)"` | 53 (61.6), used without `stats` |
| `"n"` | 53 |
| `"%"` | 61.6 |
| `"n/N (%)"` | 53/86 (61.6) |
| `"n (% (ci))"` | 53 (61.6 (51.1, 71.2)) |
| `"n (%) [events]"` | 8 (9.3) [11], the subjects and their events. For [event data](events.md) |

A list prints several rows for each category, and `stats_in_columns=True` prints them beside each other:

```python
safety.table(columns="TRT01A", stats_in_columns=True).add_count("SEX", stats=["n", "%"])
```

## Different statistics for each variable

Write one step for each kind of row, each with its own `stats`:

```python
(
    safety.table()
    .add_summary("AGE", stats="mean (sd)")
    .add_summary("WEIGHTBL", stats=["median (q1, q3)"])
    .add_count("SEX", stats="n")
)
```

The text for `AGE` prints beside the label, and the list for `WEIGHTBL` below it.

If all laboratory tests are in one variable, here `AVAL`, write a step for each test. `where` chooses the test, and
`label` names it:

```python
(
    safety.table(adlb, where={"AVISIT": "Week 8"})
    .add_summary(
        "AVAL",
        where={"PARAMCD": "ALT"},
        label="ALT (U/L)",
        stats=["n", "median (min, max)"],
    )
    .add_summary(
        "AVAL",
        where={"PARAMCD": "K"},
        label="Potassium (mmol/L)",
        stats=["n", "mean (sd)"],
    )
)
```

## The same statistics in all steps

If many steps print the same statistics, write them once in the table. `count_stats` is for `add_count`, and
`summary_stats` for `add_summary`:

```python
(
    safety.table(count_stats="n", summary_stats="mean (sd)")
    .add_summary("AGE", "WEIGHTBL")
    .add_count("SEX")
    .add_count("RACE", label="Race", stats="n (%)")
)
```

`stats` in a step replaces them, as in the last step. They are not added together. To use them in all tables of a study,
write the same two words in [`ts.subject_data`](../reference/subject_data.md#count_stats-the-same-statistics-in-all-counts).

## Add a confidence interval

Write `ci` in the text. A note below the table names the method:

```python
safety.table().add_summary("AGE", stats="mean (ci)").add_count("SEX", stats="% (ci)")
```

For a row of its own, use the full name, `mean ci` or `percent ci`:

```python
safety.table().add_summary("AGE", "WEIGHTBL", stats=["mean (sd)", "mean ci"])
```

The level and the method stand in the text too. This is a 90% interval by the exact method of Clopper and Pearson:

```python
safety.table().add_count("SEX", stats="% (90% exact ci)")
```

For a percentage, these methods are available:

| Word before `ci` | Method |
|---|---|
| `wilson` | Wilson score interval, used without a word |
| `exact` | Clopper-Pearson |
| `wald` | Normal approximation. Inaccurate for small groups |
| `jeffreys`, `agresti-coull`, `mid-p` | The methods with these names |
| `wilson corrected`, `wald corrected` | With continuity correction |

## Change the row labels

In a dictionary, write your label first, then the statistic:

```python
safety.table().add_summary(
    "AGE", stats={"Average (SD)": "mean (sd)", "Youngest, oldest": "min, max"}
)
```

## Set the decimal places inside the cell

Put the statistic in curly brackets and its format after a colon:

```python
safety.table().add_summary("WEIGHTBL", stats="{mean:.1f} ({sd:.1f})")
```

A format in curly brackets is fixed, and `.precision()` does not change it. If a `.precision()` step would change
nothing at all for this reason, it stops with an error.

## Use your own statistic

Write a function that receives the values of one cell and returns one number. Put it in the list or the dictionary:

```python
def half_range(x):
    return (max(x) - min(x)) / 2


safety.table().add_summary("TRTDURD", stats=["mean (sd)", half_range])
```

Two subjects have no value. The function gets the values without them, and the table says nothing about missing
numbers unless you ask for the statistic `"missing"`.

## Zero counts and missing results

| Case | The table prints | To change it |
|---|---|---|
| No subject in a cell | `0`, without a percent | `.cells(when="zero", text="0 (0.0)")` |
| Missing values in a count | A row "Missing" | `.cells(rows="Missing", visible=False)` takes the row away |
| Missing numbers, for example for a mean | Nothing | `stats=["mean (sd)", "missing"]` prints their number in a row |
| A statistic cannot be calculated, for example the SD of one value | `NE`, with the note "NE, not estimable" | |

```python
safety.table().add_count("RACE").cells(when="zero", text="0 (0.0)")
```

If counts below a limit may not be printed: [Hide small counts](style.md#hide-small-counts).

## The names of the statistics

Where they stand, and how to change them: [The parts of a table](parts.md#where-the-names-of-the-statistics-stand).

## All statistics

`n`, `mean`, `sd`, `median`, `q1`, `q3`, `min`, `max`, `cv`, `geometric mean`, `p95` and many more. See [the list with
formulas and examples](precision.md#all-statistics-with-formula-and-default-format).
