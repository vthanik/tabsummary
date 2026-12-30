{{signature}}

## See also

| | |
|---|---|
| [`Result.precision`](precision.md) | Set the number of decimals |
| [All statistics, with formula and default format](../guide/precision.md#all-statistics-with-formula-and-default-format) | All statistics with their formulas |
| [`summary`](summary.md), [`counts`](counts.md) | Make the table |
| [Choose the statistics](../guide/stats.md) | User guide |

## Parameters

`rows`
:   Cells of a numeric column, written as they should read: `"mean (sd)"` prints `75.2 (8.59)`.
    Default: `n`, `mean (sd)`, `median` and `min, max`.

    - One string, for example `"mean (sd)"`: one row for each column.
    - A list, for example `["n", "mean (sd)"]`: one row for each entry, below the label of the column.
      A list with one entry, for example `["mean (sd)"]`, also gives the label its own row.
    - A dictionary with the cells of each column, for example
      `{"AGE": "mean (sd)", "WEIGHTBL": ["n", "median"]}`. Columns that you do not name do not change.
    - A nested dictionary for one value of a column, such as one laboratory test, for example
      `{"PARAMCD": {"K": "mean (sd)"}}` for potassium. The table needs [a block for each
      test](#a-dictionary-in-a-dictionary-one-laboratory-test).
    - A function that receives the non-missing numbers of a group and returns a number or a string.

    A cell can contain:

    - The name of a statistic: `n`, `missing`, `mean`, `sd`, `se`, `median`, `q1`, `q3`, `iqr`,
      `min`, `max`, `range`, `cv`, `geometric mean`. [All statistics and their
      formulas](../guide/precision.md#all-statistics-with-formula-and-default-format).
    - `p` and a number from 0 to 99.9 for a percentile, for example `"p10, p90"` or `"p2.5"`.
    - `r`: the correlation, only for [`ts.correlations`](correlations.md).
    - `(ci)` after a mean, median, geometric mean, SD or `r` for its confidence interval. Other
      statistics have no interval. The level is set with `confidence` when you make the table.
      [Example](#ci-confidence-intervals).
    - A label for the row, followed by a colon and a space, for example `"Average (SD): mean (sd)"`.
    - A Python format, for example `"{mean:.2f} ({sd:.3f})"`. Every number of the cell then needs
      braces. These decimals are final. A later `.precision()` for the same statistic raises an error.

`categories`
:   Cells of a category, such as sex, of the rows of `flags`, and of [`ts.counts`](counts.md).

    - `"n (%)"`: count and percent.
    - `"n"` or `"%"`: only one of them.
    - `"n/N (%)"`: also the denominator.
    - `"n (% (ci))"`, or `"percent ci"` as a separate row: with the confidence interval of the
      percent.
    - `"row %"` and `"column %"`: percent of the row and of the column, only for
      [`ts.crosstab`](crosstab.md).
    - `"cumulative n"` and `"cumulative %"`: this row and all rows above it. Not available for yes
      or no columns and for `flags`.
    - `"sum"` and `"percent of sum"`: sum of an amount. Requires `sum_of` in the table.
    - `"n (%) [events]"`: subjects and number of events.
    - `"rate"` and `"event rate"`, also with `(ci)`: subjects with the event, or all events, per 100
      years. Requires `time_at_risk` in the table. [Example](#categories-for-rates).
    - `"years"`: denominator of the rate, in years. Requires `time_at_risk` in the table.
    - `"at risk"`: number of subjects behind the rate, that is, those with a known time. Requires
      `time_at_risk` in the table. If `at_risk` limits the row, for example to men, it is the number of
      men with a known time.
    - A list with several rows for each category, for example `["n (%)", "percent ci"]`.
    - Your own label for each of these rows, for example `["Subjects: n", "Share: %"]`.

    A list of columns in [`ts.describe`](describe.md) has no rows for categories. Pass its statistics
    as `rows`, for example `.stats(["n", "missing %", "distinct", "most frequent"])`.

`zero`
:   Text of a cell with a count of 0, printed as written, for example `zero="0 (0.0)"` or `zero="-"`.
    Default: `0`.

`no_value`
:   Text for a statistic that cannot be calculated, such as the SD of one subject, for example
    `no_value="-"`. Default: `NE` (not estimable), with a note that explains it. `no_value=""` leaves
    the cell empty.

`percent_ci`
:   Method for the confidence interval of a percent. It has an effect only if a cell shows the
    interval, for example with `categories="% (ci)"`. A note names the method.

    - `"wilson"`: the default, accurate also in small groups.
    - `"exact"`: Clopper-Pearson. Never too narrow, often wider than necessary.
    - `"wald"`: the normal approximation. Inaccurate in small groups and near 0% and 100%.
    - `"jeffreys"`, `"agresti-coull"`: similar to Wilson.
    - `"mid-p"`, `"blaker"`: close to the exact method, but narrower.
    - `"wilson corrected"`, `"wald corrected"`: with a continuity correction, slightly wider.

`rate_ci`
:   Method for the confidence interval of a rate in [`ts.counts`](counts.md). It has an effect only if
    a cell shows the interval, for example with `.stats("event rate (ci)")`. A note names the method.

    - `"exact"`: the default, from the Poisson distribution. Never too narrow.
    - `"byar"`: an approximation that is close to the exact method.
    - `"normal"`: the normal approximation. Inaccurate for few events, and the lower limit can be 0.
    - `"log"`: the normal approximation of the logarithm of the rate.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, `adlb` one row for
each laboratory result, and `adae` one row for each adverse event.

```python
import pandas as pd
import tabsummary as ts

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

### The default

By default, a numeric column has four rows, and a category shows `n (%)`:

```python
safety.summary(["AGE", "SEX"])
```

### `rows`: a string gives one row

Write the cell as it should read. With a single row, the label of the statistic is added to the
label of the column.

```python
safety.summary(["AGE", "WEIGHTBL"]).stats("mean (sd)")
```

### A list: one row for each string

```python
safety.summary("AGE").stats(["n", "mean (sd)", "median (q1, q3)", "min, max"])
```

A list with a single string also puts the statistic below the label:

```python
safety.summary(["AGE", "WEIGHTBL"]).stats(["mean (sd)"])
```

### A dictionary: different statistics for each column

The keys are columns of your data. Columns that you do not name keep their statistics.

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats(
    {"AGE": "mean (sd)", "WEIGHTBL": ["median (q1, q3)", "min, max"], "SEX": "n/N (%)"}
)
```

### A dictionary in a dictionary: one laboratory test

All tests are in one column. Name the column with the test, and then the test:

```python
week_8 = {"AVISIT": "Week 8", "PARAMCD": ["ALT", "K"]}
labs = safety.summary(adlb, "AVAL", within="PARAM", where=week_8)
labs.stats({"PARAMCD": {"ALT": "median (min, max)", "K": "mean (sd)"}})
```

### `(ci)`: confidence intervals

`(ci)` after a mean, median, geometric mean or SD adds its 95% confidence interval:

```python
safety.summary("AGE").stats(["mean (ci)", "median (ci)", "sd (ci)"])
```

`ci` belongs to the statistic before it, also with another one between them, and in a row of its own.
Here the first interval is the one of the mean, the second the one of the median:

```python
safety.summary("AGE").stats(["mean (sd) [ci]", "median", "ci"])
```

For a separate row, you can also use the full name. `low` and `high` are the single limits:

```python
safety.summary("AGE").stats(
    ["mean", "mean ci", "Lower limit: mean ci low", "Upper limit: mean ci high"]
)
```

### Other statistics

`se` is the standard error, `iqr` the interquartile range, and `missing` the number of empty
values.

```python
safety.summary("WEIGHTBL").stats(["n", "missing", "mean (se)", "iqr", "range", "cv"])
```

`p` with a number is a percentile. For example, 10% of the values lie below `p10`:

```python
safety.summary("WEIGHTBL").stats(["p10, p90", "p2.5, p97.5"])
```

Geometric statistics are common for drug concentrations. A name of two words can have a space or an
underscore: `"geometric mean"` and `"geometric_mean"` are the same. They are calculated from the logarithms
of the values:

```python
adpp = pd.read_csv("data/adpp.csv")
treated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"TRT01A": "High Dose"}
)
treated.summary(
    adpp, "AVAL", within="PARAM", where={"PARAMCD": ["CMAX", "AUCLST"]}
).stats(["n", "geometric mean (geometric cv)", "geometric mean (ci)"])
```

A column of dates can show `n`, `missing`, `min`, `max`, `mean`, `median`, `q1`, `q3` and percentiles. Each
is a date again, and a mean between two days is the earlier one:

```python
dm = pd.read_csv("data/dm.csv", parse_dates=["RFXSTDTC"])
ts.summary(dm, {"RFXSTDTC": "First dose"}, by="ACTARM").stats(
    ["n", "median", "min", "max"]
)
```

The difference of two dates is a number of days, so it has all statistics:

```python
dm["waited"] = dm["RFXSTDTC"] - dm["RFXSTDTC"].min()
ts.summary(dm, {"waited": "Days after the first patient"}, by="ACTARM")
```

[All statistics, with their
formulas](../guide/precision.md#all-statistics-with-formula-and-default-format)

### Choose the row label

The text before the colon is the row label:

```python
safety.summary("AGE").stats(
    ["Average (SD): mean (sd)", "Youngest to oldest: min to max"]
)
```

### Set the decimals in the cell

In braces, the format follows the colon. `.1f` means one decimal. Everything outside the braces prints as
you write it, so put each statistic in braces:

```python
safety.summary("AGE").stats("{mean:.2f} ({sd:.3f})")
```

### Your own function

The function receives the values of one group. Its name becomes the row label:

```python
def half_range(x):
    return (max(x) - min(x)) / 2

safety.summary("AGE").stats(["mean (sd)", half_range])
```

### `categories=`: statistics of categories

`n` is the count, `N` the denominator, and `%` the percent.

```python
safety.summary("SEX").stats(categories="n")
```

```python
safety.summary("SEX").stats(categories="%")
```

```python
safety.summary("SEX").stats(categories="n/N (%)")
```

With the confidence interval of the percent:

```python
safety.summary("SEX").stats(categories="n (% (ci))")
```

A list gives several rows for each category:

```python
safety.summary("SEX").stats(categories=["n (%)", "percent ci"])
```

`cumulative n` and `cumulative %` add up the rows from the top:

```python
safety.summary("RACE", sort="subjects").stats(
    categories=["n (%)", "cumulative n (cumulative %)"]
)
```

[Frequencies and cumulative
percentages](../guide/describe.md#frequencies-and-cumulative-percentages) in the user guide.

Numbers and categories in one call:

```python
safety.summary(["AGE", "SEX"]).stats("mean (sd)", categories="n/N (%)")
```

### `categories=` for adverse events

`events` counts all events. A subject can have several.

```python
events = safety.counts(adae, {"AEDECOD": "Adverse event"}, at_least="20%")
events.stats(categories="n (%) [events]")
```

A list can also carry your own labels:

```python
events.stats(categories=["Subjects: n (%)", "Events: events"])
```

`None` leaves the numbers of a column out, so that its rows are headings only:

```python
safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Adverse event"},
    at_least="15%",
).stats({"AEBODSYS": None})
```

### `categories=` for rates

There are two rates. Both are per 100 years, or per the number in [`per`](counts.md):

| Word | What it counts | The time, `years` |
|---|---|---|
| `"rate"` | Subjects with at least one event. Also called exposure-adjusted incidence rate | The full time of each subject. With [`until`](counts.md#until-time-at-risk-until-the-first-event) in the table, the time to the first event |
| `"event rate"` | All events, also repeated ones. Also called exposure-adjusted event rate | The full time of each subject |

The time of each subject comes from the data frame of the subjects:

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

Each statistic can also have a row of its own. `"ci"` belongs to the statistic before it:

```python
rates.stats(categories=["events", "event rate", "ci"])
```

`years` shows the denominator of the rate, so readers can verify the rate:

```python
rates.stats(categories=["events", "years", "event rate"])
```

For the rate of the first event, name the day of the event in `until`, and keep only the events after the
start. A list with both rates cannot have one row `"years"`, because their years differ:

```python
safety.counts(
    adae,
    flags={"Any adverse event": {}, "Severe": {"AESEV": "SEVERE"}},
    where={"ASTDY": [">=0", None]},
    time_at_risk="TRTDURD",
    time_unit="days",
    until="ASTDY",
).stats(categories=["n", "rate (ci)", "years"])
```

### `percent_ci=`: the interval method for a percent

The default is `"wilson"`, which is accurate in small groups too:

```python
women = safety.summary(flags={"Women": {"SEX": "F"}})
women.stats(categories="% (ci)", percent_ci="wilson")
```

`"exact"` is the Clopper-Pearson method, which is often specified in analysis plans:

```python
women.stats(categories="% (ci)", percent_ci="exact")
```

`"wald"` is the simple normal approximation. It is inaccurate in small groups:

```python
women.stats(categories="% (ci)", percent_ci="wald")
```

The other methods in one table:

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

### `rate_ci=`: the interval method for a rate

```python
safety.counts(
    adae[adae["TRTEMFL"] == "Y"],
    {"AEDECOD": "Adverse event"},
    time_at_risk="TRTDURD",
    time_unit="days",
    per=100,
    at_least="20%",
).stats("event rate (ci)", rate_ci="byar")
```

### `zero=`: the text for a count of 0

By default, the cell shows `0`:

```python
race = safety.summary({"RACE": "Race"})
race
```

```python
race.stats(zero="0 (0.0)")
```

### `no_value=`: the text for a statistic that cannot be calculated

An empty group has no mean, and a single subject has no SD. By default, the cell shows `NE`,
"not estimable":

```python
few = safety.summary("AGE", where={"RACE": "American Indian"}).stats(["n", "mean (sd)"])
few
```

```python
few.stats(no_value="-")
```

### Two calls: a rule and an exception

A later call overrides an earlier one, but only for what it names:

```python
labs.stats(["n", "mean (sd)"]).stats({"PARAMCD": {"K": "median (min, max)"}})
```

### One format for all tables

After [`ts.subject_data`](subject_data.md), the method applies to every table created from it:

```python
short = safety.stats("median (q1, q3)", categories="n")
short.summary(["AGE", "SEX"])
```

### Time-to-event tables

[`ts.survival`](survival.md) has its own statistics. `censored` counts the subjects without an
event, and `follow-up` is the median follow-up time:

```python
lung = pd.read_csv("data/lung.csv")
survival = ts.survival(
    lung, time={"days": "Days"}, event={"died": 1}, by="sex", at=[180, 360]
)
survival.stats(["events", "censored", "median (ci)", "follow-up"])
```

`event-free` is the percent without an event at the times in `at`, and `at risk` the number of
subjects still under observation:

```python
survival.stats(["median (ci)", "event-free (ci)", "at risk"])
```

### Errors

A percent belongs in `categories`:

```{.python .error}
safety.summary("SEX").stats("n (%)")
```

A statistic that does not exist. The message suggests the closest name:

```{.python .error}
safety.summary("AGE").stats("average (sd)")
```
