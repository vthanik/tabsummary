# Event rates

Events per time at risk, for example per 100 subject-years. For rates in a table, see
[`ts.counts`](../counts.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
```

The first rash of each subject, and the years at risk until then:

```python
first = adae.query("AEDECOD == 'Rash' and TRTEMFL == 'Y'").groupby("USUBJID")["ASTDY"].min()
adsl["RASHDY"] = adsl["USUBJID"].map(first)
```

## `time_at_risk`

{{stat time_at_risk}}

**Example**

```python
risk = ts.stat.time_at_risk(
    adsl["RASHDY"] / 365.25, adsl["TRTDURD"] / 365.25, group=adsl["TRT01A"]
)
risk["High Dose"]
```

## `rate`

{{stat rate}}

**Examples**

`risk` holds the number of subjects with the event, `events`, and their time at risk, `person_time`:

```python
high, placebo = risk["High Dose"], risk["Placebo"]
ts.stat.rate(high.events, high.person_time)
```

With your own numbers, 28 events in 310 years:

```python
ts.stat.rate(28, 310)
```

## `rate_difference`

{{stat rate_difference}}

**Example**

```python
ts.stat.rate_difference(
    [high.events, placebo.events], [high.person_time, placebo.person_time]
)
```

## `rate_ratio`

{{stat rate_ratio}}

**Examples**

```python
ts.stat.rate_ratio(
    [high.events, placebo.events], [high.person_time, placebo.person_time]
)
```

The exact method, for few events:

```python
ts.stat.rate_ratio(
    [high.events, placebo.events],
    [high.person_time, placebo.person_time],
    method="exact",
)
```

## `stratified_rate_ratio`

{{stat stratified_rate_ratio}}

**Example**

One row for each stratum, the first group first:

```python
ts.stat.stratified_rate_ratio([[8, 3], [20, 9]], [[90, 85], [220, 210]])
```

## `poisson_test`

{{stat poisson_test}}

**Example**

Is a rate of 28 events in 310 years higher than the known rate of 5 per 100 years?

```python
ts.stat.poisson_test(28, 310, rate=5, alternative="greater")
```
