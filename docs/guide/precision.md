# Set the decimal places

`.precision()` sets the number of decimal places. Most tables do not need it, because the defaults
follow the usual rules for clinical tables and the decimal places in your data.

| Term | Meaning |
|---|---|
| Decimal places | The digits after the decimal point. 75.2 has one |
| Significant figures | The digits of a number from the first nonzero digit. 1230, 12.3 and 0.0123 are all written with three |

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
names = {"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"}
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", labels=names)
table = safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)")
table
```

Age is recorded without decimal places, so its mean has one and its SD has two.

## Change one statistic

Each statistic is a keyword argument. Statistics that you do not name keep their format:

```python
table.precision(sd="data+1", percent=".0%")
```

A name of two words is written with an underscore: `.precision(geometric_mean=".3g")`.

## Four types of format

| Type | Format | Typical use |
|---|---|---|
| Fixed | `".1f"` for one decimal place, `".1%"` to add a percent sign | Percentages, p-values, ratios |
| Relative to the data | `"data"`, `"data+1"`, `"data+2"` | Measurements. Each column gets its own number of decimal places |
| Significant figures | `".3g"` | Drug concentrations: 1230, 12.3, 0.0123 |
| Table shell | `"xx.x"`, the same as `".1f"` | Formats copied from a table shell |

For 53 of 86 subjects, the percentage is shown as follows:

| Format | Cell |
|---|---|
| default, or `.precision(percent=".1f")` | 53 (61.6) |
| `.precision(percent=".1%")` | 53 (61.6%) |
| `.precision(percent=".0%")` | 53 (62%) |

A difference between two percentages has the same number of decimal places as the percentages:

```python
safety.summary(["SEX"]).compare("Placebo", groups=["High Dose"]).precision(percent=".0%")
```

## Change one column

Use a dictionary with the column name as the key:

```python
table.precision({"WEIGHTBL": ".2f"})
```

## Change one laboratory test

```python
week_8 = safety.summary(
    adlb, "AVAL", within="PARAM", where={"AVISIT": "Week 8", "PARAMCD": ["ALT", "K"]}
).stats("mean (sd)")
week_8.precision({"PARAMCD": {"K": ".1f"}})
```

The SD of potassium (`K`) now also has one decimal place, because `".1f"` applies to every measured
statistic of that test. To change the number of decimal places that the data are assumed to have, use
`data`. The mean still gets one more, and the SD two more:

```python
week_8.precision(data={"PARAMCD": {"K": 1, "ALT": 0}})
```

Only `data` accepts plain numbers. If a column of your data already holds the number of decimal
places, name it, for example `.precision(data="DECIMALS")`.

## Change all measurements

```python
week_8.precision(".3g")
```

Counts, percentages and p-values are not affected.

`".3g"` differs from the format `.3g` in Python. It always shows three significant figures and never
uses an exponent:

| Value | Here | Python |
|---|---|---|
| 1234.56 | 1230 | 1.23e+03 |
| 2.5 | 2.50 | 2.5 |
| 0.9996 | 1.00 | 1 |
| 1.005 | 1.01 | 1 |

## Default decimal places

The mean has one decimal place more than the data, and the SD two more. There is one limit: values
that were converted to another unit can have many decimal places, such as 2.2954 for calcium. The mean
is then shown with as many decimal places as three significant figures need, and at least one. **A
format that you set yourself is never shortened.** `.precision(mean="data+1")` shows all of them.

Each value is rounded once, from full precision, and a half is rounded up, as in SAS. For 1 of 16
subjects (6.25%), Python prints 6.2, while SAS and this package print 6.3.

| Case | Shown as |
|---|---|
| A percentage close to 0 or 100 | `1 (<0.1)` and `2499 (>99.9)`, never 0.0 or 100.0 |
| A very small p-value | `<0.001`, never 0.000 |
| A ratio of 1000 or more | `>999.99`, as in SAS |
| Negative zero | `0.0`, never `-0.0` |

## All statistics, with formula and default format

The examples use the baseline weight of the 86 subjects on placebo, in kilograms, recorded with one
decimal place.

{{words}}

`x` is a value, `n` the number of values, `ln` the natural logarithm and `t` the quantile of the t
distribution with n - 1 degrees of freedom. `Empirical distribution function with averaging` is the
default definition of percentiles in SAS (`PCTLDEF=5`) and `type = 2` in R. R has a different default, so
its quartiles can differ in small groups.

**The logarithm of zero and of negative values is not defined.** The geometric statistics are then shown
as `NE`, and a footnote gives the number of these values. The package never excludes them silently. To
exclude them, select the positive values with `where`, for example `where={"AVAL": ">0"}`.

### Counts, percentages and comparisons

{{other_words}}

`difference` sets the decimal places of all differences, and `ratio` those of all ratios:
`.precision(ratio=".3f")`. `ci` sets only the confidence limits: `.precision(ci=".1f")`.

## Common errors

A column name used as a keyword argument:

```{.python .error}
table.precision(AGE=".1f")
```

A number instead of a format:

```{.python .error}
table.precision({"WEIGHTBL": 2})
```

A format that is already fixed inside the cell:

```{.python .error}
safety.summary(["AGE"]).stats("{mean:.1f}").precision(mean=".2f")
```
