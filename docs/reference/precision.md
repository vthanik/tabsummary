{{signature}}

## Precision formats

Use these strings in `what`, or for a single statistic:

| Format | Meaning | Example |
|---|---|---|
| `".1f"` | One decimal. `".0f"` means none, and up to 99 are possible | 61.6 |
| `".1%"` | One decimal and a percent sign. Only for percentages | 61.6% |
| `".3g"` | Three significant figures, from `".1g"` to `".9g"` | 1230, 12.3, 0.0123 |
| `"data"` | As many decimals as the data have. Only for measured statistics | 75 |
| `"data+1"`, `"data+2"` | One or two decimals more than the data have, up to `"data+9"`. `"data-1"` is not possible | 75.2, 75.21 |
| `"xx.x"` | One decimal, written as in a table shell. Only the number of `x` after the point counts. `"xx.x%"` adds the percent sign | 61.6 |

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | Choose the statistics |
| [All statistics, with formula and default format](../guide/precision.md#all-statistics-with-formula-and-default-format) | All statistics with their formulas and default decimals |
| [Set the decimal places](../guide/precision.md) | User guide |

## Parameters

`what`
:   Precision for many statistics at once, in one of the [formats](#precision-formats) above.

    - One format, for example `".1f"`: for all measured statistics of the table, such as means, SDs
      and medians. Counts, percentages, ratios and p-values do not change.
    - A dictionary with the precision of each column, for example `{"WEIGHTBL": ".2f"}`. For a
      category, it applies to the percentages.
    - A nested dictionary for one value of a column, such as one laboratory test, for example
      `{"PARAMCD": {"K": ".2f"}}` for potassium.

    A precision for a column applies to all its measured statistics alike. To give the SD one more
    decimal than the mean, use `data`.

`data`
:   Number of decimals in the data. The mean is then shown with one more, the SD with two more, and
    minimum and maximum with the same number. By default, it is detected from the values. Set it if
    that is not possible, for example after a conversion of units.

    - One number for all columns, for example `data=1`.
    - A dictionary for one column, for example `data={"WEIGHTBL": 1}`, or for single tests, for
      example `data={"PARAMCD": {"ALT": 0, "K": 2}}`.
    - The name of a column of the data that holds the number of decimals, for example
      `data="DECIMALS"`. Each number is a whole number from 0 to 12.

`date`
:   How a date is written, with the [format codes of
    Python](https://docs.python.org/3/library/datetime.html#format-codes): `date="%d %b %Y"` gives
    17 Jan 2024. Default: `"%Y-%m-%d"`, which gives 2024-01-17. [Example](#date-the-format-of-dates).

`statistics`
:   Precision of single statistics, passed by name, for example `.precision(mean=".2f", sd=".3f")`.
    Statistics that you do not name keep their precision. In a name with a space or a hyphen, use `_`,
    for example `geometric_mean`. A statistic that the table does not show gives a warning, for example
    `odds_ratio` for a table of hazard ratios.

    - `mean`, `sd`, `se`, `median`, `q1`, `min` and all other [statistics of
      `.stats()`](../guide/precision.md#all-statistics-with-formula-and-default-format).
      [Example](#statistics-one-statistic-for-example-mean).
    - `ci`: limits of all confidence intervals, also those of comparisons.
      [Example](#ci-only-the-limits-of-an-interval).
    - `percent`: percentages, and differences of percentages. If you set it, 100 percent also has
      the decimals, `86 (100.0)`. Otherwise it is `86 (100)`. [Example](#percent-compare-percents).
    - `difference`: differences of `.compare()`. Default: the decimals of the compared numbers.
      [Example](#difference-p-comparisons-and-p-values).
    - `ratio`: all ratios, or one type with `risk_ratio`, `odds_ratio`, `hazard_ratio`, `rate_ratio`
      or `mean_ratio`. Default: two decimals. [Example](#ratio-every-ratio).
    - `p`: p-values. Default: three decimals, with `<0.001` for smaller values. With `".2f"`, the
      smallest value is `<0.01`, and with `".4f"` `<0.0001`.
    - `event_free`: percent without the event at a time. [Example](#event_free-time-to-an-event).

    Counts have no decimals, so `n` raises an error. You cannot combine `what` as a dictionary with
    names in one call. Use [two calls](#two-calls-a-rule-and-an-exception).

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adlb` one row
for each laboratory result.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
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

By default, the number of decimals follows the usual rules for clinical trials and depends on
the data. Percentages have one decimal. See [the default
rules](../guide/precision.md#default-decimal-places).

```python
table = safety.summary(["WEIGHTBL", "SEX"]).stats(["mean (sd)", "min, max"])
table
```

ALT has no decimals in the data and potassium has one, so their means have one and two:

```python
week_8 = {"AVISIT": "Week 8", "PARAMCD": ["ALT", "K"]}
labs = safety.summary(adlb, "AVAL", within="PARAM", where=week_8)
labs = labs.stats(["mean (sd)", "min, max"])
labs
```

### `statistics`: one statistic, for example `mean=`

The parameter name is the statistic, and `.2f` means two decimals. Statistics that you do not
name keep their format.

```python
table.precision(mean=".2f", sd=".2f")
```

Some names also change numbers that depend on the statistic:

| Name | Changes |
|---|---|
| `mean` | The mean, its interval, and the difference of the means |
| `percent` | The percentages, and their differences, which never have a percent sign |
| `difference` | Every difference, of means and of percentages |
| `ci` | The limits of every interval. It has precedence over the names above and over `ratio` |

Here the means have two decimals, the difference one, and all limits none:

```python
safety.summary("AGE").stats("mean (ci)").compare("Placebo").precision(
    mean=".2f", difference=".1f", ci=".0f"
)
```

### `"data"`, `"data+1"`, `"data+2"`: from your data

`"data"` means as many decimals as the data have, and `"data+1"` one more. This is applied to
each test separately:

```python
labs.precision(mean="data", sd="data+1")
```

`"data+2"` means two more. Formats that you set are never shortened:

```python
labs.precision(mean="data+2", sd="data+2")
```

### `percent=`: compare percents

Without decimals:

```python
table.precision(percent=".0f")
```

With a percent sign and one decimal:

```python
table.precision(percent=".1%")
```

With a percent sign and no decimals:

```python
table.precision(percent=".0%")
```

`cumulative percent` uses the format of `percent`. Set its own format by its name:

```python
safety.summary(["RACE"]).stats(categories="n (%) cumulative %").precision(
    percent=".1f", cumulative_percent=".0f"
)
```

### `"xx.x"`: as in a table shell

Table shells often use `xx.x` for one decimal. You can copy it:

```python
table.precision(mean="xx.xx", sd="xx.xxx", percent="xx%")
```

### `what` as a string: one format for all statistics

This changes measured statistics such as means, SDs and medians. Counts and percentages keep
their format.

```python
table.precision(".1f")
```

### `".3g"`: three significant figures

Use significant figures for drug concentrations, or if a table contains both large and small
numbers:

```python
adpp = pd.read_csv("data/adpp.csv")
treated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"TRT01A": "High Dose"}
)
drug = treated.summary(
    adpp, "AVAL", within="PARAM", where={"PARAMCD": ["AUCLST", "CMAX"]}
)
drug.stats(["mean", "sd", "geometric mean"]).precision(".3g")
```

### `what` as a dictionary: different decimals for each column

```python
table.precision({"WEIGHTBL": ".2f"})
```

It also works for a category:

```python
table.precision({"SEX": ".0f"})
```

### A dictionary in a dictionary: one laboratory test

Name the column with the test, and then the test:

```python
labs.precision({"PARAMCD": {"K": ".2f"}})
```

### `data=`: set the decimals of the data

Set the number of decimals in the data if it cannot be detected. The mean still has one more,
and the SD two more. One number for all columns:

```python
labs.precision(data=1)
```

A dictionary for single tests:

```python
labs.precision(data={"PARAMCD": {"ALT": 0, "K": 2}})
```

Or the name of a column with the number of decimals:

```python
adlb["DECIMALS"] = adlb["PARAMCD"].map({"ALT": 0, "K": 1})
safety.summary(adlb, "AVAL", within="PARAM", where=week_8).stats("mean (sd)").precision(
    data="DECIMALS"
)
```

### `date=`: the format of dates

```python
dm = pd.read_csv("data/dm.csv", parse_dates=["RFXSTDTC"])
first = ts.summary(dm, {"RFXSTDTC": "First dose"}, by="ACTARM").stats("min, max")
first
```

```python
first.precision(date="%d %b %Y")
```

### `ci=`: only the limits of an interval

```python
safety.summary("AGE").stats("mean (ci)").precision(ci=".2f")
```

### `geometric_mean=`: a statistic with two words

Use an underscore for the space:

```python
drug.stats("geometric mean (geometric cv)").precision(
    geometric_mean=".2f", geometric_cv=".0f"
)
```

### `difference=`, `p=`: comparisons and p-values

```python
compared = safety.summary("WEIGHTBL").stats("mean (sd)").compare("Placebo").p_values()
compared.precision(difference=".2f", p=".4f")
```

### `ratio=`: every ratio

This applies to risk ratios, odds ratios, hazard ratios and all other ratios:

```python
ratios = safety.summary("SEX").compare(
    "Placebo", ["risk ratio (ci)", "odds ratio (ci)"], groups=["High Dose"]
)
ratios.precision(ratio=".3f")
```

Only one type of ratio:

```python
ratios.precision(risk_ratio=".1f")
```

### `event_free=`: time to an event

`event-free` is the percent without an event at a given time. Use an underscore for the hyphen
too:

```python
lung = pd.read_csv("data/lung.csv")
survival = ts.survival(
    lung, time={"days": "Days"}, event={"died": 1}, by="sex", at=[180, 360]
)
survival.compare("Men").precision(event_free=".0%", hazard_ratio=".3f")
```

### Two calls: a rule and an exception

A later call overrides an earlier one, so start with the general rule. In the other order, the rule also
replaces the exception, and a warning says so:

```python
labs.precision(".1f").precision({"PARAMCD": {"K": ".2f"}})
```

### One precision for all tables

After [`ts.subject_data`](subject_data.md), the method applies to every table created from it:

```python
short = safety.precision(sd="data+1", percent=".0%")
short.summary(["WEIGHTBL", "SEX"])
```

### Errors

The parameter names are statistics. For a column of your data, use a dictionary:

```{.python .error}
safety.summary("AGE").precision(AGE=".2f")
```

A number without quotation marks, such as `{"WEIGHTBL": 2}`, is not possible, because it could refer to the
table or to the data. Write `".2f"`, or use `data`.

Formats in the braces of `.stats()` have precedence:

```{.python .error}
table.stats("{mean:.1f} ({sd:.2f})").precision(mean=".2f")
```
