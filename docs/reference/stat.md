# `tabsummary.stat`

Every statistic is also a function in `ts.stat`. Use it if you need one number or one test, without
a table. Click a name in the lists below for its parameters and examples.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
high = adsl.query("TRT01A == 'High Dose'")["WEIGHTBL"]
placebo = adsl.query("TRT01A == 'Placebo'")["WEIGHTBL"]

ts.stat.t_test(high, placebo)
```

**Input.** `x`, `y`, `time`, `event`, `group` and similar parameters are lists of values: a Python
list, a NumPy array, or a column of a data frame. Missing values are left out. The functions for
percentages take counts instead: `events` is the number of subjects with the event in each group, and
`out_of` the number of all subjects.

```python
ts.stat.risk_difference(events=[28, 12], out_of=[75, 75])
```

**Result.** A descriptive statistic is a number. A test or an estimate is an `Answer`. It prints one
line for each value, in three parts: the estimate, the test, and more numbers of the method. A
function with several results prints a table with one row for each:

```python
groups = {name: rows["WEIGHTBL"] for name, rows in adsl.groupby("TRT01A")}
ts.stat.tukey(groups)
```

A model is a `Fit`, which [`ts.model`](model.md) shows as a table.

Write the name of a line after a dot to use its value. The numbers are not rounded then. Values below
`More` are in a dictionary.

```python
answer = ts.stat.t_test(high, placebo)
answer.p_value
answer.more["sd_pooled"]
```

**Methods.** `help(ts.stat.risk_difference)` lists the methods of a function, with the option of SAS
or R that gives the same result. If you know the name of a statistic in SAS or R, search for it with
[`ts.stat.find`](#find), or see [SAS and R equivalents](../guide/names.md).

## `find`

{{stat find}}

**Examples**

```python
ts.stat.find("PROC FREQ")
```

```python
ts.stat.find("compare two percents")
```

{{statistics}}
