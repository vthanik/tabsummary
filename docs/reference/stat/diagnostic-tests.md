# Diagnostic tests

How well a test or a score tells subjects with a disease from subjects without. For the curve as a
figure, see [`ts.plot.roc`](../plot/roc.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

liver = pd.read_csv("data/liver.csv")
```

## `diagnostic`

{{stat diagnostic}}

**Examples**

231 patients have the disease and a positive test, 27 have it and a negative test. 32 healthy subjects have a
positive test, 54 a negative one.

```python
ts.stat.diagnostic(tp=231, fp=32, fn=27, tn=54)
```

With exact intervals:

```python
ts.stat.diagnostic(tp=231, fp=32, fn=27, tn=54, method="exact")
```

## `roc`

{{stat roc}}

**Examples**

How well does bilirubin at baseline predict death?

```python
died = liver["outcome"] == "died"
curve = ts.stat.roc(died, liver["bilirubin"])
curve.estimate, curve.conf_low, curve.conf_high
```

The best cutoff, with its sensitivity and specificity:

```python
curve.more["best"]
```

## `compare_roc`

{{stat compare_roc}}

**Example**

Bilirubin against albumin. Here, a low value of albumin points to death, so the values get a minus
sign:

```python
ts.stat.compare_roc(died, liver["bilirubin"], -liver["albumin"])
```
