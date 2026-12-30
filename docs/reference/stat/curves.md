# Curves

The numbers behind three figures. To draw them, use [`ts.plot.ecdf`](../plot/ecdf.md),
[`ts.plot.qq`](../plot/qq.md) and [`ts.plot.scatter`](../plot/scatter.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
```

## `cumulative`

{{stat cumulative}}

**Example**

```python
ts.stat.cumulative(adsl["AGE"])
```

## `normal_plot`

{{stat normal_plot}}

**Example**

```python
ts.stat.normal_plot(adsl["WEIGHTBL"])
```

## `smooth`

{{stat smooth}}

**Example**

The smoothed weight at three heights:

```python
places, heights = ts.stat.smooth(
    adsl["HEIGHTBL"], adsl["WEIGHTBL"], at=[150, 165, 180]
)
heights
```
