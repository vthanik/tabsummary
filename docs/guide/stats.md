# Choose the statistics

`.stats()` sets **what** a cell shows. Write the cell as it should appear: `"mean (sd)"`,
`"median (q1, q3)"`, `"n/N (%)"`. The decimal places are set separately, with
[`.precision()`](precision.md).

| Term | Meaning |
|---|---|
| Numeric column | A measurement such as age or weight, described by a mean, a median and similar statistics |
| Categorical column | A characteristic such as sex, described by a count and a percentage for each category |
| Method | A function written after the table with a dot, such as `.stats(...)` |

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A",
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "HEIGHTBL": "Height (cm)",
            "TRTDURD": "Days on treatment", "SEX": "Sex"},
)
safety.summary(["AGE", "SEX"])
```

These are the default statistics.

## Statistics for numeric columns

Each string in the list makes one row:

```python
safety.summary(["AGE", "WEIGHTBL"]).stats(["n", "mean (sd)", "median (q1, q3)"])
```

With a single string there is one row per column, and the name of the statistic follows the label:

```python
safety.summary(["HEIGHTBL", "WEIGHTBL"]).stats("mean (sd)")
```

A list with one string gives the label its own row, with the statistic below it:

```python
safety.summary(["AGE", "WEIGHTBL"]).stats(["mean (sd)"])
```

## Statistics for categorical columns

```python
safety.summary(["SEX"]).stats(categories="n/N (%)")
```

| Value | Cell |
|---|---|
| `categories="n (%)"` | 53 (61.6), the default |
| `categories="n"` | 53 |
| `categories="%"` | 61.6 |
| `categories="n/N (%)"` | 53/86 (61.6) |
| `categories="n (% (ci))"` | 53 (61.6 (51.1, 71.2)) |
| `categories="n (%) [events]"` | 8 (9.3) [11], for [event data](events.md) only |

## Add a confidence interval

Add `(ci)` after a mean, a median or a percentage. The footnote states the method.

```python
safety.summary(["AGE", "SEX"]).stats("mean (ci)", categories="% (ci)")
```

For a separate row, use the full name: `mean ci` or `percent ci`.

```python
safety.summary(["AGE", "SEX"]).stats(
    ["mean (sd)", "mean ci"], categories=["n (%)", "percent ci"]
)
```

The default interval for a percentage is the Wilson interval. To use another method, set
`percent_ci`:

```python
safety.summary(["SEX"]).stats(categories="% (ci)", percent_ci="exact")
```

| `percent_ci` | Method |
|---|---|
| `"wilson"` | Wilson score interval, the default |
| `"exact"` | Clopper-Pearson |
| `"wald"` | Normal approximation. Inaccurate for small groups |
| `"jeffreys"`, `"agresti-coull"`, `"mid-p"`, `"blaker"` | The methods with these names |
| `"wilson corrected"`, `"wald corrected"` | With continuity correction |

For a 90% confidence interval, use `ts.summary(..., confidence=0.90)`.

## Different statistics for each column

Use a dictionary with the column names as keys:

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats({
    "AGE": "mean (sd)",
    "WEIGHTBL": ["median (q1, q3)"],
    "SEX": "n",
})
```

The text for `AGE` prints beside the label, and the list for `WEIGHTBL` below it. Use a list for every
column if all labels should have their own row.

## Different statistics for one laboratory test

All tests share one value column, here `AVAL`. Use a nested dictionary: the column that names the test,
then the test.

```python
adlb = pd.read_csv("data/adlb.csv")
week_8 = safety.summary(
    adlb, "AVAL", within="PARAM", where={"AVISIT": "Week 8", "PARAMCD": ["ALT", "K"]}
)
week_8.stats(["n", "mean (sd)"]).stats({"PARAMCD": {"K": "median (min, max)"}})
```

Here `K` is potassium. The dictionary `{"PARAMCD": {"K": ...}}` follows the same pattern as
`where={"PARAMCD": "K"}`. The other test keeps its statistics.

## Change the row labels

Write the label before a colon:

```python
safety.summary(["AGE"]).stats(["Average (SD): mean (sd)", "Youngest, oldest: min, max"])
```

## Set the decimal places inside the cell

For full control of one cell, use curly brackets. The format follows the colon:

```python
safety.summary(["WEIGHTBL"]).stats("{mean:.1f} ({sd:.1f})")
```

This format is fixed. A later `.precision(mean=".2f")` raises an error.

## Use your own statistic

Pass a function. It receives the values of one group:

```python
def half_range(x):
    return (max(x) - min(x)) / 2


safety.summary(["TRTDURD"]).stats(["mean (sd)", half_range])
```

## Zero counts and missing results

| Case | Default | To change it |
|---|---|---|
| No subjects | `0`, without a percentage | `.stats(zero="0 (0.0)")` |
| The statistic cannot be calculated, for example the SD of one value | `NE` (not estimable) | `.stats(no_value="-")` |

```python
safety.summary(["RACE"]).stats(zero="0 (0.0)")
```

## Four rules

1. **The keys of a dictionary are columns of your data.** In a nested dictionary, the inner keys are
   values of that column.
2. **Keyword arguments are statistics.** For example, `.precision({"weight": ".2f"})` refers to a column
   `weight` of your data, and `.precision(sd=".2f")` to the SD.
3. **The last call takes precedence.** Set the general format first, then the exceptions. A call
   changes only what it names.
4. **A format inside curly brackets is fixed.**

If a general format follows an exception, it replaces the exception, and the package gives a warning.

## All statistics

`n`, `mean`, `sd`, `median`, `q1`, `q3`, `min`, `max`, `cv`, `geometric mean`, `p95` and many more.
See [the list with formulas and
examples](precision.md#all-statistics-with-formula-and-default-format).
