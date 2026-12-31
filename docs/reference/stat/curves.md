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

**Examples**

```python
ts.stat.cumulative(adsl["AGE"])
```

| Part of the result | Meaning |
|---|---|
| `value`, `count` | Each different value, and how many values are up to it |
| `proportion` | The same as a proportion of all values |
| `n` | All values |
| `up_to(75)`, `from_(75)` | How many values are 75 or less, and 75 or more |

```python
ages = ts.stat.cumulative(adsl["AGE"])
ages.up_to(75), ages.from_(75), ages.n
```

## `normal_plot`

{{stat normal_plot}}

**Examples**

```python
ts.stat.normal_plot(adsl["WEIGHTBL"])
```

| Part of the result | Meaning |
|---|---|
| `expected`, `value` | The position of each point: the normal quantile and the sorted value |
| `mean`, `sd` | Of the values |
| `line([-2, 2])` | The heights of the line of a normal distribution at these quantiles |
| `low`, `high` | The limits of each point |

```python
ts.stat.normal_plot(adsl["WEIGHTBL"]).line([-2, 0, 2])
```

## `smooth`

{{stat smooth}}

**Examples**

The smoothed weight at three heights:

```python
places, heights = ts.stat.smooth(
    adsl["HEIGHTBL"], adsl["WEIGHTBL"], at=[150, 165, 180]
)
heights
```

A smaller `span` follows the points more closely, and `degree=1` uses straight lines:

```python
spans = [0.3, 0.75, 1]
pd.DataFrame(
    [
        ts.stat.smooth(adsl["HEIGHTBL"], adsl["WEIGHTBL"], at=places, span=name)[1]
        for name in spans
    ],
    index=spans,
    columns=places,
)
```

```python
ts.stat.smooth(adsl["HEIGHTBL"], adsl["WEIGHTBL"], at=places, degree=1)[1]
```
