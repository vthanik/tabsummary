# Say how exact a number prints

`.precision()` says how many decimals a number gets. Most tables do not need it: the
package looks at your data and picks the decimals of a usual trial table.

| Word | What it means |
|---|---|
| Decimal | A digit behind the point. 75.2 has one |
| Significant figures | Digits that count, wherever the point is. 1230, 12.3 and 0.0123 all have three |

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
names = {"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"}
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", labels=names)
table = safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)")
table
```

Age has no decimals in the data, so its mean gets one and its SD gets two.

## Change one statistic

A word before `=` is a statistic. You write only what differs; the rest stays.

```python
table.precision(sd="data+1", percent=".0%")
```

A statistic of two words gets an underscore: `.precision(geometric_mean=".3g")`.

## Four kinds of precision

| Kind | You write | Use it for |
|---|---|---|
| Fixed | `".1f"` for one decimal, `".1%"` with a percent sign | Percents, p-values, ratios |
| From the data | `"data"`, `"data+1"`, `"data+2"` | Measured values. Each column gets its own decimals |
| Significant figures | `".3g"` | Drug concentrations: 1230, 12.3, 0.0123 |
| As in a table shell | `"xx.x"` is the same as `".1f"` | Copying from a paper plan |

For 53 of 86 people, the percent prints like this:

| You write | The cell |
|---|---|
| nothing, or `.precision(percent=".1f")` | 53 (61.6) |
| `.precision(percent=".1%")` | 53 (61.6%) |
| `.precision(percent=".0%")` | 53 (62%) |

A difference of two percents follows the percents beside it, so both have the same digits:

```python
safety.summary(["SEX"]).compare("Placebo", groups=["High Dose"]).precision(percent=".0%")
```

## Change one column

A dictionary is always your data:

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

Look at the SD of potassium: it has one decimal too, because `".1f"` is for all measured
numbers of that test. If you want to say how many decimals the data have, use `data=`. Then
the mean still gets one more, and the SD two more:

```python
week_8.precision(data={"PARAMCD": {"K": 1, "ALT": 0}})
```

`data=` is the only place for a plain number. If a column of your data already holds the
decimals, name it: `.precision(data="DECIMALS")`.

## Change all measured numbers

```python
week_8.precision(".3g")
```

This leaves counts, percents and p-values as they are.

`".3g"` is not the `.3g` of Python. We read only the 3, and never print an exponent:

| Value | Here | Python |
|---|---|---|
| 1234.56 | 1230 | 1.23e+03 |
| 2.5 | 2.50 | 2.5 |
| 0.9996 | 1.00 | 1 |
| 1.005 | 1.01 | 1 |

## What happens if you write nothing

The mean gets one decimal more than the data, and the SD two more. There is a limit. Values
that were converted to another unit have long tails, such as 2.2954 for calcium. So a mean gets
as many decimals as it needs for three digits, and at least one. **What you write yourself is
never cut.** With `.precision(mean="data+1")` you get all of them.

A value is rounded once, from the full number, and a half goes up, as in SAS. Python prints
6.2 for 1 of 16. SAS prints 6.3, and so do we.

| Case | Prints |
|---|---|
| Very few, or nearly all | `1 (<0.1)` and `2499 (>99.9)`, never 0.0 or 100.0 |
| A very small p-value | `<0.001`, never 0.000 |
| A ratio of 1000 or more | `>999.99`, as in SAS |
| Minus zero | `0.0`, never `-0.0` |

## Every word, its formula and its default

The examples are the weight at the start of the 86 people on placebo, in kilograms. The data
have one decimal.

{{words}}

`x` is a value, `n` the number of values, `ln` the natural logarithm and `t` the value of the t
distribution with n - 1 degrees of freedom. "SAS rule 5" is the usual rule of SAS for
percentiles (`PCTLDEF=5`). R has another default, so its quartiles can differ in small groups.

**A zero or a negative value has no logarithm.** The geometric statistics then print `NE`, and a
note says how many values were 0. The package never leaves them out by itself. If they do not
belong there, say it: `where={"AVAL": ">0"}`.

### Counts, percents and comparisons

{{other_words}}

`difference` sets the decimals of every difference, and `ratio` those of every ratio:
`.precision(ratio=".3f")`. `ci` sets only the limits: `.precision(ci=".1f")`.

## If it stops

A column written as a statistic:

```{.python .error}
table.precision(AGE=".1f")
```

A number instead of a precision:

```{.python .error}
table.precision({"WEIGHTBL": 2})
```

Digits that are already fixed in the cell:

```{.python .error}
safety.summary(["AGE"]).stats("{mean:.1f}").precision(mean=".2f")
```
