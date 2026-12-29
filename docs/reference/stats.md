{{signature}}

## See also

| | |
|---|---|
| [`Result.precision`](precision.md) | How many decimals the numbers get |
| [All words for a cell](../guide/precision.md#every-word-its-formula-and-its-default) | Each word with its formula |
| [`summary`](summary.md), [`counts`](counts.md) | Make the table first |
| [Change what stands in a cell](../guide/stats.md) | The guide to it |

## Parameters

`rows`
:   What stands in the cells of a column of numbers. Write the cell as you want to read it, with the
    names of the statistics in it: `"mean (sd)"` prints `75.2 (8.59)`.

    - One text, `.stats("mean (sd)")`: one row for each column.
    - A list, `.stats(["n", "mean (sd)"])`: one row for each text, in your order.
    - A dictionary, `.stats({"AGE": "mean (sd)", "WEIGHTBL": ["n", "median"]})`: the name of your
      column stands left, its cell right. Columns that you do not name stay as they were.
    - A dictionary in a dictionary, `.stats({"PARAMCD": {"K": "mean (sd)"}})`: left the column, then
      one of its values, then the cell. Use it if one column holds many laboratory tests. The table
      needs [a block for each test](#a-dictionary-in-a-dictionary-one-laboratory-test).
    - A function of your own, `.stats(half_range)`. It gets the numbers of one group without the
      empty ones, and gives back a number or a text.

    What you can write in a cell:

    - The names that are used most: `n`, `missing`, `mean`, `sd`, `se`, `median`, `q1`, `q3`, `iqr`,
      `min`, `max`, `range`, `cv`, `geometric mean`. [All names with their
      formulas](../guide/precision.md#every-word-its-formula-and-its-default).
    - `p` and a number: a percentile, `"p10, p90"`.
    - `(ci)` behind a mean, a median, a geometric mean or an SD: its interval. How sure it is, you
      say with `confidence=` where you make the table.
    - Your name for the row, then a colon and a space: `"Average (SD): mean (sd)"`.
    - Curly brackets with the decimals: `"{mean:.2f} ({sd:.3f})"`. These decimals are final, so a
      later `.precision()` for them stops.

    If you leave it out, a column of numbers gets `n`, `mean (sd)`, `median` and `min, max`.

`categories`
:   What stands in the cells of a category, such as sex, and of the lines from `flags=` and
    [`ts.counts`](counts.md). It has its own word because a percent is not a statistic of a number.

    - `"n (%)"`: the count and the percent. You get this if you write nothing.
    - `"n"` or `"%"`: only one of them.
    - `"n/N (%)"`: also the number of people that are 100%.
    - `"n (% (ci))"`, or `"percent ci"` in a row of its own: with the interval of the percent.
    - `"row %"` and `"column %"`, only in a [cross table](crosstab.md): the count as a percent of its
      line, and of its column.
    - `"cumulative n"` and `"cumulative %"`: this line and all lines above it together. For a yes or
      no, and for the lines of `flags=`, there is nothing to add up.
    - `"sum"` and `"percent of sum"`: the sum of an amount. The table needs `sum_of=`.
    - `"n (%) [events]"`: people, and all events. One person can have several events.
    - `"event rate"` and `"event rate (ci)"`: events for 100 years. The table needs `time_at_risk=`.
      [See the example](#categories-for-adverse-events).
    - `"years"`: the time that a rate divides by, in years. The table needs `time_at_risk=`. With
      `"rate"` it is the time until the first event, with `"event rate"` all the time.
    - A list, `["n (%)", "percent ci"]`: several rows for each value.

    A list of columns in [`ts.describe`](describe.md) has no lines for categories, so write its words
    in the first place:
    `.stats(["n", "missing %", "distinct", "most frequent"])`.

`zero`
:   The text of a cell when nobody is in it. It is `0` if you write nothing. Some plans want
    `zero="0 (0.0)"` or `zero="-"`. The text prints exactly as you write it.

`no_value`
:   The text for something that cannot be calculated, for example the SD of one person or the mean
    of nobody. It is `NE`, "not estimable", if you write nothing, and a note explains it.
    `no_value="-"` prints a line, and `no_value=""` leaves the place empty.

`percent_ci`
:   How the interval of a percent is calculated. It has an effect only if a cell shows this
    interval, so write it with `categories="% (ci)"`.

    - `"wilson"`: also good for small groups. You get it if you write nothing.
    - `"exact"`: Clopper-Pearson. It is never too narrow, and often wider than it must be. Many
      study plans ask for it.
    - `"wald"`: the simple formula of many books. It is poor for small groups, and for percents
      near 0 or 100.
    - `"jeffreys"`, `"agresti-coull"`: about as wide as Wilson.
    - `"mid-p"`, `"blaker"`: nearer to the exact method, but less wide.
    - `"wilson corrected"`, `"wald corrected"`: with a continuity correction, so a little wider.

    Take the one that your plan names. A note below the table says which one it is.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `adlb` one row for each
laboratory result, and `adae` one row for each adverse event.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"},
)
```

### Without this step

A column of numbers gets four rows, and a category gets "n (%)":

```python
safety.summary(["AGE", "SEX"])
```

### `rows`: one text is one row

Write the cell as you want to read it. The name of the statistic moves beside the name of the
column.

```python
safety.summary(["AGE", "WEIGHTBL"]).stats("mean (sd)")
```

### A list: one row for each text

```python
safety.summary("AGE").stats(["n", "mean (sd)", "median (q1, q3)", "min, max"])
```

### A dictionary: each column its own cell

The first word is a column of your data. A column that you do not name stays as it was.

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats(
    {"AGE": "mean (sd)", "WEIGHTBL": ["median (q1, q3)", "min, max"], "SEX": "n/N (%)"}
)
```

### A dictionary in a dictionary: one laboratory test

All tests stand in one column. Name the column that says which test it is, and then the test:

```python
week_8 = {"AVISIT": "Week 8", "PARAMCD": ["ALT", "K"]}
labs = safety.summary(adlb, "AVAL", within="PARAM", where=week_8)
labs.stats({"PARAMCD": {"ALT": "median (min, max)", "K": "mean (sd)"}})
```

### `(ci)`: an interval

A 95% interval (CI) holds the values that fit your data. Write `(ci)` behind a mean, a median, a
geometric mean or an SD:

```python
safety.summary("AGE").stats(["mean (ci)", "median (ci)", "sd (ci)"])
```

In a row of its own it needs its full name. `low` and `high` give one end alone:

```python
safety.summary("AGE").stats(
    ["mean", "mean ci", "Lower limit: mean ci low", "Upper limit: mean ci high"]
)
```

### Other statistics

`se` is the standard error, `iqr` the distance from `q1` to `q3`, and `missing` counts empty values.

```python
safety.summary("WEIGHTBL").stats(["n", "missing", "mean (se)", "iqr", "range", "cv"])
```

`p` and a number is a percentile. Below `p10` are 10% of the values:

```python
safety.summary("WEIGHTBL").stats(["p10, p90", "p2.5, p97.5"])
```

Geometric statistics are for drug concentrations. They use the logarithm of the values:

```python
adpp = pd.read_csv("data/adpp.csv")
treated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"TRT01A": "High Dose"}
)
treated.summary(
    adpp, "AVAL", within="PARAM", where={"PARAMCD": ["CMAX", "AUCLST"]}
).stats(["n", "geometric mean (geometric cv)", "geometric mean (ci)"])
```

[All words, with their formulas](../guide/precision.md#every-word-its-formula-and-its-default)

### Your own name for a row

It stands in front of a colon:

```python
safety.summary("AGE").stats(
    ["Average (SD): mean (sd)", "Youngest to oldest: min to max"]
)
```

### Digits inside the cell

In curly brackets the number of decimals stands behind the colon. `.1f` is one decimal.

```python
safety.summary("AGE").stats("{mean:.2f} ({sd:.3f})")
```

### Your own function

It gets the numbers of one group. Its name becomes the name of the row:

```python
def half_range(x):
    return (max(x) - min(x)) / 2


safety.summary("AGE").stats(["mean (sd)", half_range])
```

### `categories=`: the cell of a category

`n` is the count, `N` the number of patients in the group, and `%` the percent.

```python
safety.summary("SEX").stats(categories="n")
```

```python
safety.summary("SEX").stats(categories="%")
```

```python
safety.summary("SEX").stats(categories="n/N (%)")
```

With an interval of the percent:

```python
safety.summary("SEX").stats(categories="n (% (ci))")
```

A list gives several rows for each value:

```python
safety.summary("SEX").stats(categories=["n (%)", "percent ci"])
```

`cumulative n` and `cumulative %` add up the lines from the top:

```python
safety.summary("RACE", sort="subjects").stats(
    categories=["n (%)", "cumulative n (cumulative %)"]
)
```

[More about it](../guide/describe.md#frequencies-and-cumulative-percent)

Numbers and categories in one step:

```python
safety.summary(["AGE", "SEX"]).stats("mean (sd)", categories="n/N (%)")
```

### `categories=` for adverse events

`events` counts every event. One patient can have several.

```python
events = safety.counts(adae, {"AEDECOD": "Adverse event"}, at_least="20%")
events.stats(categories="n (%) [events]")
```

`event rate` is all events for 100 years of treatment. The table of the patients says how long each
one was treated:

```python
rates = safety.counts(
    adae,
    {"AEDECOD": "Adverse event"},
    at_least="20%",
    time_at_risk="TRTDURD",
    time_unit="days",
)
rates.stats(categories="event rate (ci)")
```

`years` is the time behind the rate, so that a reader can calculate the rate again:

```python
rates.stats(categories=["events", "years", "event rate"])
```

### `percent_ci=`: the method for the interval of a percent

Without this word it is `"wilson"`, a method that is also good for small groups:

```python
women = safety.summary(flags={"Women": {"SEX": "F"}})
women.stats(categories="% (ci)", percent_ci="wilson")
```

`"exact"` is the method of Clopper and Pearson. Many study plans ask for it:

```python
women.stats(categories="% (ci)", percent_ci="exact")
```

`"wald"` is the simple formula of many books. It is poor for small groups:

```python
women.stats(categories="% (ci)", percent_ci="wald")
```

The others in one table:

```python
others = ["jeffreys", "agresti-coull", "mid-p", "blaker"]
others += ["wilson corrected", "wald corrected"]
intervals = [women.stats(categories="% (ci)", percent_ci=name) for name in others]
pd.DataFrame(
    {
        "percent_ci=": others,
        "Placebo": [table.cell("Women", "Placebo") for table in intervals],
        "High Dose": [table.cell("Women", "High Dose") for table in intervals],
    }
)
```

### `zero=`: the cell when there is nobody

Without it the cell is `0`:

```python
race = safety.summary({"RACE": "Race"})
race
```

```python
race.stats(zero="0 (0.0)")
```

### `no_value=`: the cell for what cannot be calculated

Nobody has no mean, and one patient alone has no SD. Without this word the cell is `NE`, "not
estimable":

```python
few = safety.summary("AGE", where={"RACE": "American Indian"}).stats(["n", "mean (sd)"])
few
```

```python
few.stats(no_value="-")
```

### Two steps: the rule, then the exception

The last step wins, and it changes only what it names:

```python
labs.stats(["n", "mean (sd)"]).stats({"PARAMCD": {"K": "median (min, max)"}})
```

### One cell for all tables

After [`ts.subject_data`](subject_data.md) the step changes every table that comes from it:

```python
short = safety.stats("median (q1, q3)", categories="n")
short.summary(["AGE", "SEX"])
```

### Time to an event

[`ts.survival`](survival.md) has words of its own. `censored` counts the people without the event
when the study ended, and `follow-up` is the median time that people were watched:

```python
lung = pd.read_csv("data/lung.csv")
survival = ts.survival(
    lung, time={"days": "Days"}, event={"died": 1}, by="sex", at=[180, 360]
)
survival.stats(["events", "censored", "median (ci)", "follow-up"])
```

`event-free` is the percent without the event at the times of `at=`, and `at risk` the people who
are still watched then:

```python
survival.stats(["median (ci)", "event-free (ci)", "at risk"])
```

### When something is wrong

A percent needs `categories=`:

```{.python .error}
safety.summary("SEX").stats("n (%)")
```

A word that is not a statistic stops, and the message shows the nearest one:

```{.python .error}
safety.summary("AGE").stats("average (sd)")
```
