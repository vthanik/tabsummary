# Descriptive statistics

Each function takes the values of one variable and gives one number. The table calls the same functions: write the
name of a statistic in `stats` of [`.add_summary()`](../table/add_summary.md) to see it for each group.

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adpp = pd.read_csv("data/adpp.csv")
age = adsl["AGE"]
cmax = adpp.loc[adpp["PARAMCD"] == "CMAX", "AVAL"]
```

The result is a normal Python number. You can calculate with it, or round it with `round(ts.stat.mean(age), 1)`.

## `describe`

{{stat describe}}

**Examples**

All statistics of one variable at once. The result is a dictionary.

```python
every = ts.stat.describe(age)
every
```

One of them, by its name:

```python
every["mean"]
```

An interval is a pair, here with a level of 90%:

```python
ts.stat.describe(age, confidence=0.90)["geometric mean ci"]
```

## `n`

{{stat n}}

**Example**

Two of the 254 subjects have no duration of treatment:

```python
ts.stat.n(adsl["TRTDURD"])
```

## `missing`

{{stat missing}}

**Example**

The same variable has two empty values:

```python
ts.stat.missing(adsl["TRTDURD"])
```

## `mean`

{{stat mean}}

**Examples**

```python
ts.stat.mean(age)
```

For each treatment:

```python
adsl.groupby("TRT01A")["AGE"].apply(ts.stat.mean).to_dict()
```

## `median`

{{stat median}}

**Example**

```python
ts.stat.median(age)
```

## `mode`

{{stat mode}}

**Example**

```python
ts.stat.mode(age)
```

## `smallest`

{{stat smallest}}

**Example**

```python
ts.stat.smallest(age)
```

## `largest`

{{stat largest}}

**Example**

```python
ts.stat.largest(age)
```

## `total`

{{stat total}}

**Example**

```python
ts.stat.total(adsl["TRTDURD"])
```

## `value_range`

{{stat value_range}}

**Example**

```python
ts.stat.value_range(age)
```

## `q1`

{{stat q1}}

**Example**

```python
ts.stat.q1(age)
```

## `q3`

{{stat q3}}

**Example**

```python
ts.stat.q3(age)
```

## `quantile`

{{stat quantile}}

**Example**

The 90th percentile:

```python
ts.stat.quantile(age, 0.9)
```

## `iqr`

{{stat iqr}}

**Example**

```python
ts.stat.iqr(age)
```

## `sd`

{{stat sd}}

**Example**

```python
ts.stat.sd(age)
```

## `variance`

{{stat variance}}

**Example**

```python
ts.stat.variance(age)
```

## `se`

{{stat se}}

**Example**

```python
ts.stat.se(age)
```

## `cv`

{{stat cv}}

**Example**

The result is a percentage: the SD is 11% of the mean.

```python
ts.stat.cv(age)
```

## `mad`

{{stat mad}}

**Examples**

```python
ts.stat.mad(age)
```

```python
ts.stat.mad(age, scaled=True)
```

## `trimmed_mean`

{{stat trimmed_mean}}

**Example**

The mean without the lowest 5% and the highest 5% of the values:

```python
ts.stat.trimmed_mean(age, proportion=0.05)
```

## `skewness`

{{stat skewness}}

**Example**

A negative value: a few subjects are much younger than the others.

```python
ts.stat.skewness(age)
```

## `kurtosis`

{{stat kurtosis}}

**Example**

```python
ts.stat.kurtosis(age)
```

## `geometric_mean`

{{stat geometric_mean}}

**Example**

The usual mean for drug concentrations, here for Cmax:

```python
ts.stat.geometric_mean(cmax)
```

## `geometric_sd`

{{stat geometric_sd}}

**Example**

```python
ts.stat.geometric_sd(cmax)
```

## `geometric_se`

{{stat geometric_se}}

**Example**

```python
ts.stat.geometric_se(cmax)
```

## `geometric_cv`

{{stat geometric_cv}}

**Example**

The result is a percentage.

```python
ts.stat.geometric_cv(cmax)
```

## `frequencies`

{{stat frequencies}}

**Example**

The number of subjects in each treatment group, with cumulative counts:

```python
ts.stat.frequencies([86, 96, 72])
```
