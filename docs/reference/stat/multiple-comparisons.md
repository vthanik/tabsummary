# Multiple comparisons

Several comparisons in one study need adjusted p-values. In a table, use the parameter `correct_for`
of [`.add_comparison()`](../table/add_comparison.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
groups = {name: values for name, values in adsl.groupby("TRT01A")["WEIGHTBL"]}
```

## `adjust_p`

{{stat adjust_p}}

**Examples**

```python
ts.stat.adjust_p([0.010, 0.030, 0.040], "holm")
```

All methods for these three p-values:

```python
methods = ["holm", "bonferroni", "hochberg", "hommel", "sidak", "fdr", "by"]
pd.DataFrame(
    [ts.stat.adjust_p([0.010, 0.030, 0.040], name) for name in methods], index=methods
)
```

## `dunnett`

{{stat dunnett}}

**Example**

Each dose against placebo:

```python
ts.stat.dunnett(groups, "Placebo")
```

## `tukey`

{{stat tukey}}

**Examples**

Each group against each other group:

```python
ts.stat.tukey(groups)
```

A single result has the names of its groups in `more`:

```python
first = ts.stat.tukey(groups)[0]
first.more["group"], first.more["reference"], first.p_value
```
