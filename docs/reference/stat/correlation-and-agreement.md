# Correlation and agreement

How two measurements go together, and how well two methods or two raters agree. For a table of
correlations, see [`ts.correlations`](../correlations.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
```

## `correlation`

{{stat correlation}}

**Examples**

```python
ts.stat.correlation(adsl["HEIGHTBL"], adsl["WEIGHTBL"])
```

All methods:

```python
methods = ["pearson", "spearman", "kendall"]
height, weight = adsl["HEIGHTBL"], adsl["WEIGHTBL"]
answers = [ts.stat.correlation(height, weight, name) for name in methods]
pd.DataFrame(answers, index=methods)[["estimate", "conf_low", "conf_high", "p_value"]]
```

With the interval of R:

```python
ts.stat.correlation(height, weight, bias_adjusted=False)
```

## `association`

{{stat association}}

**Example**

Two rows, the treatments, and five ordered answers:

```python
ts.stat.association([[26, 26, 23, 18, 9], [6, 7, 9, 14, 23]])
```

## `kappa`

{{stat kappa}}

**Examples**

Two central readers rated the same images as normal, borderline or abnormal:

```python
ts.stat.kappa([[10, 4, 1], [5, 10, 12], [2, 4, 12]])
```

With weights, so that borderline is closer to normal than abnormal is:

```python
ts.stat.kappa([[10, 4, 1], [5, 10, 12], [2, 4, 12]], weights="linear")
```

```python
ts.stat.kappa([[10, 4, 1], [5, 10, 12], [2, 4, 12]], weights="quadratic")
```

## `icc`

{{stat icc}}

**Examples**

Four subjects, each rated by the same three raters:

```python
ratings = [[9, 7, 8], [6, 5, 6], [8, 6, 8], [3, 2, 4]]
ts.stat.icc(ratings)
```

All models, for one rater and for the mean of the three:

```python
models = [1, 2, 3]
pd.DataFrame(
    {
        "one rater": [ts.stat.icc(ratings, name).estimate for name in models],
        "mean": [ts.stat.icc(ratings, name, average=True).estimate for name in models],
    },
    index=models,
)
```

## `bland_altman`

{{stat bland_altman}}

**Example**

Systolic blood pressure of the same subjects, measured with a new and an old device:

```python
new = [122, 135, 118, 141, 128, 150, 133, 126]
old = [120, 138, 115, 139, 130, 145, 131, 127]
ts.stat.bland_altman(new, old)
```
