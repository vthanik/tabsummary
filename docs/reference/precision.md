{{signature}}

## How you write a precision

These texts work in `what` and behind `=`:

| You write | You get | An example |
|---|---|---|
| `".1f"` | One decimal. `".0f"` is none | 61.6 |
| `".1%"` | The same with the percent sign. For a mean the call stops | 61.6% |
| `".3g"` | Three significant figures | 1230, 12.3, 0.0123 |
| `"data"` | As many decimals as your data have, for measured numbers only | 75 |
| `"data+1"`, `"data+2"` | One or two more than your data have | 75.2, 75.21 |
| `"xx.x"` | One decimal, written as in a paper plan. `"xx.x%"` has the sign | 61.6 |

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | What stands in the cell |
| [All words and their defaults](../guide/precision.md#every-word-its-formula-and-its-default) | How many decimals each statistic gets |
| [Say how exact a number prints](../guide/precision.md) | The guide to it |

## Parameters

`what`
:   Changes many statistics at once. [How you write a precision](#how-you-write-a-precision).

    - One text, `.precision(".1f")`: all measured numbers of the table, such as means, SDs and
      medians. Counts, percents, ratios and p-values stay.
    - A dictionary, `.precision({"WEIGHTBL": ".2f"})`: only this column of your data. Its name
      stands left, the precision right. For a category it changes the percents.
    - A dictionary in a dictionary, `.precision({"PARAMCD": {"K": ".2f"}})`: only the rows where the
      column has this value, for example one laboratory test.

    `".2f"` for a column is for all its measured numbers, the mean and the SD too. If the SD must
    have one more, use `data=`.

`data`
:   How many decimals your data have. The package finds it by itself, by looking at the values. Say
    it yourself if it cannot see it, for example when the values were converted to another unit.
    The mean then gets one decimal more, the SD two more, and the smallest and largest value as
    many as the data.

    - A number, `data=1`: for all columns.
    - A dictionary, `data={"PARAMCD": {"ALT": 0, "K": 2}}`, or `data={"WEIGHTBL": 1}`: for one test
      or one column.
    - A text, `data="DECIMALS"`: the name of a column of your data that holds the number, a whole
      number from 0 to 12. Another number, for example an age, stops the call.

    This is the only place for a number without a point and `f`.

`statistics`
:   The name of a statistic, then `=` and the precision: `.precision(mean=".2f", sd=".3f")`. You
    can write several. What you do not name stays as it was. A space or a hyphen in the name
    becomes `_`, as in `geometric_mean=`.

    - `mean=`, `sd=`, `se=`, `median=`, `q1=`, `min=` and all other [names of
      `.stats()`](../guide/precision.md#every-word-its-formula-and-its-default).
      [Example](#statistics-one-statistic-for-example-mean).
    - `ci=`: only the limits of the intervals. [Example](#ci-only-the-limits-of-an-interval).
    - `percent=`: percents. A difference of two percents follows it. [Example](#percent-percents).
    - `difference=`: the differences of `.compare()`. Without it they have the decimals of the
      numbers beside them. [Example](#difference-p-comparisons-and-p-values).
    - `ratio=`: every ratio, or only one kind with `risk_ratio=`, `odds_ratio=`, `hazard_ratio=`,
      `rate_ratio=` and `mean_ratio=`. Two decimals without it. [Example](#ratio-every-ratio).
    - `p=`: p-values. Three decimals without it, and a very small one prints as `<0.001`.
    - `event_free=`: the percent without the event at a time.
      [Example](#event_free-time-to-an-event).

    `n=` stops, because a count has no decimals. In one step you write a dictionary or names, not
    both. Make [two steps](#two-steps-the-rule-then-the-exception) of it.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `adlb` one row for each
laboratory result.

```python
import pandas as pd
import tabular_summary as ts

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

### Without this step

The package looks at your data and picks the decimals of a usual trial table. A percent gets one
decimal. [How it picks](../guide/precision.md#what-happens-if-you-write-nothing)

```python
table = safety.summary(["WEIGHTBL", "SEX"]).stats(["mean (sd)", "min, max"])
table
```

ALT has no decimals in the data and potassium has one, so their means differ:

```python
week_8 = {"AVISIT": "Week 8", "PARAMCD": ["ALT", "K"]}
labs = safety.summary(adlb, "AVAL", within="PARAM", where=week_8)
labs = labs.stats(["mean (sd)", "min, max"])
labs
```

### `statistics`: one statistic, for example `mean=`

A word before `=` is a statistic. `.2f` means two decimals. What you do not name stays as it was.

```python
table.precision(mean=".2f", sd=".2f")
```

### `"data"`, `"data+1"`, `"data+2"`: from your data

`"data"` prints as many decimals as the data have, and `"data+1"` one more. Each test gets its own:

```python
labs.precision(mean="data", sd="data+1")
```

`"data+2"` is two more. What you write yourself is never cut:

```python
labs.precision(mean="data+2", sd="data+2")
```

### `percent=`: percents

Without decimals:

```python
table.precision(percent=".0f")
```

With the percent sign and one decimal:

```python
table.precision(percent=".1%")
```

With the sign and no decimals:

```python
table.precision(percent=".0%")
```

`cumulative percent` follows `percent=`. Give it another number of decimals with its own name:

```python
safety.summary(["RACE"]).stats(categories="n (%) cumulative %").precision(
    percent=".1f", cumulative_percent=".0f"
)
```

### `"xx.x"`: as in a table shell

A paper plan often shows `xx.x` for one decimal. Copy it:

```python
table.precision(mean="xx.xx", sd="xx.xxx", percent="xx%")
```

### `what` as one text: all measured numbers

It changes means, SDs, medians and the like. Counts and percents stay as they are.

```python
table.precision(".1f")
```

### `".3g"`: three significant figures

Significant figures are the digits that count, wherever the point is. Use them for drug
concentrations, or when large and small numbers stand in one table:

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

### `what` as a dictionary: one column of your data

```python
table.precision({"WEIGHTBL": ".2f"})
```

It works for a category too:

```python
table.precision({"SEX": ".0f"})
```

### A dictionary in a dictionary: one laboratory test

Name the column that says which test it is, and then the test:

```python
labs.precision({"PARAMCD": {"K": ".2f"}})
```

### `data=`: how many decimals your data have

Say it yourself if the package cannot see it. The mean still gets one more, and the SD two more. One
number for all columns:

```python
labs.precision(data=1)
```

A dictionary for single tests:

```python
labs.precision(data={"PARAMCD": {"ALT": 0, "K": 2}})
```

Or the name of a column of your data that holds the number:

```python
adlb["DECIMALS"] = adlb["PARAMCD"].map({"ALT": 0, "K": 1})
safety.summary(adlb, "AVAL", within="PARAM", where=week_8).stats("mean (sd)").precision(
    data="DECIMALS"
)
```

### `ci=`: only the limits of an interval

```python
safety.summary("AGE").stats("mean (ci)").precision(ci=".2f")
```

### `geometric_mean=`: a statistic of two words

Write an underscore for the space:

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

It is for risk ratios, odds ratios, hazard ratios and the like:

```python
ratios = safety.summary("SEX").compare(
    "Placebo", ["risk ratio (ci)", "odds ratio (ci)"], groups=["High Dose"]
)
ratios.precision(ratio=".3f")
```

Only one kind of ratio:

```python
ratios.precision(risk_ratio=".1f")
```

### `event_free=`: time to an event

`event-free` is the percent without the event at a time. A hyphen becomes an underscore too:

```python
lung = pd.read_csv("data/lung.csv")
survival = ts.survival(
    lung, time={"days": "Days"}, event={"died": 1}, by="sex", at=[180, 360]
)
survival.compare("Men").precision(event_free=".0%", hazard_ratio=".3f")
```

### Two steps: the rule, then the exception

The last step wins, so write the general rule first:

```python
labs.precision(".1f").precision({"PARAMCD": {"K": ".2f"}})
```

### For all tables at once

After [`ts.subject_data`](subject_data.md) the step changes every table that comes from it:

```python
short = safety.precision(sd="data+1", percent=".0%")
short.summary(["WEIGHTBL", "SEX"])
```

### When something is wrong

A word before `=` is a statistic. A column of your data needs a dictionary:

```{.python .error}
safety.summary("AGE").precision(AGE=".2f")
```

A number alone is not clear, because it can mean the table or the data:

```{.python .error}
table.precision({"WEIGHTBL": 2})
```

Digits in the curly brackets of `.stats()` are final:

```{.python .error}
table.stats("{mean:.1f} ({sd:.2f})").precision(mean=".2f")
```
