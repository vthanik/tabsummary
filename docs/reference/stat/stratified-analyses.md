# Stratified analyses

These functions compare two groups within strata, for example within each sex or site, and combine the
results. Each stratum is one row: the events of the first group, then those of the second group.

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts
```

The subjects who stopped treatment early, on the high dose and on placebo. The first row holds the women, the second
row the men:

```python
events = [[22, 19], [23, 9]]
out_of = [[35, 53], [37, 33]]
```

## `cmh`

{{stat cmh}}

**Examples**

```python
ts.stat.cmh(events, out_of)
```

For more than two groups or categories, give one table for each stratum:

```python
adsl = pd.read_csv("data/adsl.csv")
tables = [
    pd.crosstab(some["TRT01A"], some["AGEGR1"]) for _, some in adsl.groupby("SEX")
]
ts.stat.cmh(tables)
```

## `common_risk_difference`

{{stat common_risk_difference}}

**Examples**

```python
ts.stat.common_risk_difference(events, out_of)
```

```python
ts.stat.common_risk_difference(events, out_of, method="miettinen-nurminen")
```

## `common_risk_ratio`

{{stat common_risk_ratio}}

**Example**

```python
ts.stat.common_risk_ratio(events, out_of)
```

## `common_odds_ratio`

{{stat common_odds_ratio}}

**Example**

```python
ts.stat.common_odds_ratio(events, out_of)
```

## `stratified_proportion`

{{stat stratified_proportion}}

**Example**

One group only, here the high dose: 22 of 35 women and 23 of 37 men.

```python
ts.stat.stratified_proportion([22, 23], out_of=[35, 37])
```

## `breslow_day`

{{stat breslow_day}}

**Example**

```python
ts.stat.breslow_day(events, out_of)
```

## `zelen`

{{stat zelen}}

**Example**

```python
ts.stat.zelen(events, out_of)
```

## `gail_simon`

{{stat gail_simon}}

**Examples**

```python
ts.stat.gail_simon(events, out_of)
```

For any other effect, such as differences of means in three regions:

```python
ts.stat.gail_simon(estimates=[-2.1, -0.4, 1.3], std_errors=[0.8, 0.9, 1.0])
```

## `mantel_fleiss`

{{stat mantel_fleiss}}

**Example**

```python
ts.stat.mantel_fleiss(events, out_of)
```

## `van_elteren`

{{stat van_elteren}}

**Example**

The duration of treatment, compared within women and within men:

```python
high = adsl.query("TRT01A == 'High Dose'")
placebo = adsl.query("TRT01A == 'Placebo'")
ts.stat.van_elteren(high["TRTDURD"], placebo["TRTDURD"], high["SEX"], placebo["SEX"])
```
