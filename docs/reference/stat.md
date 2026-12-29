# `tabular_summary.stat`

Every statistic is also a function in `ts.stat`. Use it if you need one number or one test, without
a table:

```python
import pandas as pd
import tabular_summary as ts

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

**Result.** A descriptive statistic is a number. A test or an estimate is an `Answer` with the
attributes `estimate`, `conf_low`, `conf_high`, `statistic`, `p_value`, `method` and others. A model
is a `Fit`, which [`ts.model`](model.md) shows as a table.

```python
ts.stat.t_test(high, placebo).p_value
```

**Methods.** `help(ts.stat.risk_difference)` lists the methods of a function, with the option of SAS
or R that gives the same result. If you know the name of a statistic in SAS or R, search for it with
`ts.stat.find("PROC FREQ")`, or see [How SAS and R names map](../guide/names.md).

{{statistics}}
