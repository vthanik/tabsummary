# Change what stands in a cell

`.stats()` says **what** stands in a cell. You write the cell the way you want to read it:
`"mean (sd)"`, `"median (q1, q3)"`, `"n/N (%)"`. How exact the numbers are is a separate step,
[`.precision()`](precision.md).

| Word | What it means |
|---|---|
| Numbers | A column such as age or weight. It gets a mean, a median and so on |
| Categories | A column such as sex. Each value gets a count and a percent |
| Step | A word with a dot in front, written after the table: `.stats(...)` |

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A",
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"},
)
safety.summary(["AGE", "SEX"])
```

This is what you get without a step.

## Pick the rows for all numbers

Each text in the list makes one row:

```python
safety.summary(["AGE", "WEIGHTBL"]).stats(["n", "mean (sd)", "median (q1, q3)"])
```

With one text there is only one row, and the name of the statistic moves beside the name of
the column:

```python
safety.summary(["AGE", "WEIGHTBL"]).stats("mean (sd)")
```

## Pick the cell for all categories

```python
safety.summary(["SEX"]).stats(categories="n/N (%)")
```

| You write | The cell |
|---|---|
| `categories="n (%)"` | 53 (61.6). You get this if you write nothing |
| `categories="n"` | 53 |
| `categories="%"` | 61.6 |
| `categories="n/N (%)"` | 53/86 (61.6) |
| `categories="n (% (ci))"` | 53 (61.6 (51.1, 71.2)) |
| `categories="n (%) [events]"` | 8 (9.3) [11]. Only for [events](events.md) |

## Add an interval

Write `(ci)` behind a mean, a median or a percent. The note below the table says how it was
calculated.

```python
safety.summary(["AGE", "SEX"]).stats("mean (ci)", categories="% (ci)")
```

In a row of its own, the interval needs its full name: `mean ci` or `percent ci`.

```python
safety.summary(["AGE", "SEX"]).stats(
    ["mean (sd)", "mean ci"], categories=["n (%)", "percent ci"]
)
```

The interval of a percent is by Wilson. If your plan asks for another one, name it:

```python
safety.summary(["SEX"]).stats(categories="% (ci)", percent_ci="exact")
```

| `percent_ci=` | The method |
|---|---|
| `"wilson"` | Wilson. You get this if you write nothing |
| `"exact"` | Clopper-Pearson |
| `"wald"` | The simple one of many textbooks. Poor for small groups |
| `"jeffreys"`, `"agresti-coull"`, `"mid-p"`, `"blaker"` | By these names in papers |
| `"wilson corrected"`, `"wald corrected"` | With continuity correction |

An interval of 90%: `ts.summary(..., confidence=0.90)`.

## Give each column its own cell

Write a dictionary. The first word is a column of your data:

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats({
    "AGE": "mean (sd)",
    "WEIGHTBL": "median (q1, q3)",
    "SEX": "n",
})
```

## Give one laboratory test its own cell

All tests stand in one column, `AVAL`. Go one level deeper: first the column that names the
test, then the test.

```python
adlb = pd.read_csv("data/adlb.csv")
week_8 = safety.summary(
    adlb, "AVAL", within="PARAM", where={"AVISIT": "Week 8", "PARAMCD": ["ALT", "K"]}
)
week_8.stats(["n", "mean (sd)"]).stats({"PARAMCD": {"K": "median (min, max)"}})
```

`{"PARAMCD": {"K": ...}}` reads like `where={"PARAMCD": "K"}`. The other test stays as it was.

## Use your own words for a row

Put them in front of a colon:

```python
safety.summary(["AGE"]).stats(["Average (SD): mean (sd)", "Youngest, oldest: min, max"])
```

## Write the digits into the cell

For one special cell, use curly brackets. The digits stand behind the colon:

```python
safety.summary(["AGE"]).stats("{mean:.1f} ({sd:.1f})")
```

These digits are final. A later `.precision(mean=".2f")` stops and says so.

## Use a statistic of your own

Give a function. It gets the numbers of one group:

```python
def half_range(x):
    return (max(x) - min(x)) / 2


safety.summary(["AGE"]).stats(["mean (sd)", half_range])
```

## Say what an empty cell prints

| Case | You get | To change it |
|---|---|---|
| Nobody | `0`, without a percent | `.stats(zero="0 (0.0)")` |
| Cannot be calculated, such as the SD of one person | `NE`, "not estimable" | `.stats(no_value="-")` |

```python
safety.summary(["RACE"]).stats(zero="0 (0.0)")
```

## Four rules, and nothing else to learn

1. **The first word in a dictionary is a column of your data.** If another dictionary follows,
   its words are values of that column.
2. **A word before `=` is a statistic.** `.precision({"weight": ".2f"})` is your column, and
   `.precision(sd=".2f")` is the SD.
3. **The last step wins.** Write the general rule first, then the exception. A step changes
   only what it names.
4. **Digits inside curly brackets stay.**

If you turn rule 3 around, the general rule wipes out your exception. The package warns you
when that happens.

## All words for a cell

`n`, `mean`, `sd`, `median`, `q1`, `q3`, `min`, `max`, `cv`, `geometric mean`, `p95` and many
more. [The list with formulas and examples](precision.md#every-word-its-formula-and-its-default).
