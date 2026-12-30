# Multiple comparisons

Several comparisons in one study need adjusted p-values. In a table, use the parameter `correct_for`
of [`.p_values()`](../p_values.md).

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

```python
ts.stat.adjust_p([0.010, 0.030, 0.040], "bonferroni")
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

**Example**

Each group against each other group:

```python
ts.stat.tukey(groups)
```
