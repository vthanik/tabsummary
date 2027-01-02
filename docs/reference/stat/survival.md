# Survival

Time to an event, with censoring. For tables and figures, see [`.add_survival()`](../table/add_survival.md) and
[`ts.plot.survival`](../plot/survival.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
os = adtte.query("PARAMCD == 'OS'").merge(adsl, on="USUBJID")
```

The variable `CNSR` is 1 for a censored subject, so the event is `CNSR == 0`. The time is in months.

```python
months = os["AVAL"]
died = os["CNSR"] == 0
arm = os["TRT01P"]
```

## `kaplan_meier`

{{stat kaplan_meier}}

**Examples**

The curve of the new drug. `.at()` gives the survival at your time points:

```python
new = arm == "New drug"
curve = ts.stat.kaplan_meier(months[new], died[new])
curve.at([6, 12, 18])
```

The median, and another quantile:

```python
curve.median()
```

```python
curve.quantile(0.25)
```

| Part of the result | Meaning |
|---|---|
| `at(12)`, `at([6, 12])` | The survival with its interval: a list with one answer for each time |
| `median()`, `quantile(0.25)` | The time by which this proportion of the subjects had the event |
| `at_risk_at([0, 6])` | The number of subjects at risk just before each time |
| `mean_until(18)` | The mean time without the event during the first 18 months (RMST) |
| `steps()` | The corners of the curve, for your own figure |
| `n`, `total_events` | All subjects, and all events |
| `time`, `at_risk`, `events`, `censored`, `survival`, `std_error`, `conf_low`, `conf_high` | One value for each time |

If no subject was observed for that long, or if the curve does not fall to a quantile, the answer is `nan` and
its `note` says why.

```python
curve.at_risk_at([0, 6, 12]), curve.n, curve.total_events
```

```python
curve.mean_until(18)
```

Each `conf_type`, with the interval of the median:

```python
scales = ["log-log", "log", "plain"]
curves = [ts.stat.kaplan_meier(months[new], died[new], conf_type=name) for name in scales]
answers = [curve.median() for curve in curves]
pd.DataFrame(answers, index=scales)[["estimate", "conf_low", "conf_high"]]
```

The survival at 12 months:

```python
answers = [curve.at(12)[0] for curve in curves]
pd.DataFrame(answers, index=scales)[["estimate", "conf_low", "conf_high"]]
```

## `life_table`

{{stat life_table}}

[`ts.plot.hazard`](../plot/hazard.md) draws the hazard of these intervals.

**Examples**

```python
ts.stat.life_table(months[new], died[new], breaks=range(0, 30, 6))
```

| Column | Meaning |
|---|---|
| `start`, `end` | The interval. The last one has no end |
| `events`, `censored` | Subjects with the event, and censored subjects, in the interval |
| `effective` | Subjects at risk: those at the start minus half of the censored ones |
| `failure` | The proportion with the event among the subjects who enter the interval |
| `survival` | The proportion without the event at the start of the interval |
| `median_left` | The median time that is left at the start |
| `density` | The proportion of all subjects with the event, per unit of time |
| `hazard` | The rate of events in the middle of the interval, per unit of time |

`std_error` belongs to `survival`. The names that end in `_se` are the standard errors of the other columns.

With times in whole months, `closed` decides in which interval an event at month 6 counts:

```python
whole = months[new].round()
sides = ["left", "right"]
tables = [
    ts.stat.life_table(whole, died[new], breaks=range(0, 30, 6), closed=name)
    for name in sides
]
pd.DataFrame([table.events for table in tables], index=sides, columns=tables[0].start)
```

## `log_rank`

{{stat log_rank}}

**Examples**

```python
ts.stat.log_rank(months, died, arm)
```

Stratified by the stage of the disease:

```python
ts.stat.log_rank(months, died, arm, strata=os["STAGE"])
```

With more weight on early events:

```python
ts.stat.log_rank(months, died, arm, method="wilcoxon")
```

All methods. Fleming-Harrington needs `rho`, `gamma` or both:

```python
methods = ["log-rank", "wilcoxon", "tarone-ware", "peto", "modified peto"]
answers = [ts.stat.log_rank(months, died, arm, method=name) for name in methods]
pd.DataFrame(answers, index=methods)[["statistic", "p_value"]]
```

```python
weights = {"early": (1, 0), "late": (0, 1), "middle": (1, 1)}
answers = [
    ts.stat.log_rank(
        months, died, arm, method="fleming-harrington", rho=rho, gamma=gamma
    )
    for rho, gamma in weights.values()
]
pd.DataFrame(answers, index=weights)[["statistic", "p_value"]]
```

One-sided: do subjects on the new drug have fewer events than on chemotherapy?

```python
ts.stat.log_rank(months, died, arm, reference="Chemotherapy", alternative="less")
```

A trend over ordered groups, here the stage of the disease:

```python
ts.stat.log_rank(months, died, os["STAGE"], trend=True)
```

## `log_rank_one_sample`

{{stat log_rank_one_sample}}

**Examples**

Is survival with the new drug different from a known median of 12 months?

```python
ts.stat.log_rank_one_sample(months[new], died[new], median=12)
```

Another known curve, here one with a hazard of 0.04 per month in the first year and 0.08 after it:

```python
ts.stat.log_rank_one_sample(
    months[new],
    died[new],
    cumulative_hazard=lambda month: 0.04 * month + 0.04 * (month - 12).clip(0),
    alternative="less",
)
```

## `hazard_ratio`

{{stat hazard_ratio}}

**Examples**

```python
ts.stat.hazard_ratio(months, died, arm, reference="Chemotherapy")
```

Stratified, and adjusted for age:

```python
ts.stat.hazard_ratio(
    months,
    died,
    arm,
    reference="Chemotherapy",
    strata=os["STAGE"],
    covariates={"AGE": os["AGE"]},
)
```

Each value of `ties`, with times in quarters of a year, so that many events have the same time:

```python
quarters = (months / 3).round()
ties = ["efron", "breslow", "exact", "discrete"]
answers = [
    ts.stat.hazard_ratio(quarters, died, arm, reference="Chemotherapy", ties=name)
    for name in ties
]
pd.DataFrame(answers, index=ties)[["estimate", "conf_low", "conf_high", "p_value"]]
```

Each test:

```python
tests = ["wald", "score", "likelihood ratio"]
answers = [
    ts.stat.hazard_ratio(months, died, arm, reference="Chemotherapy", test=name)
    for name in tests
]
pd.DataFrame(answers, index=tests)[["statistic", "p_value", "conf_low", "conf_high"]]
```

## `survival_difference`

{{stat survival_difference}}

**Example**

The difference in survival at 12 months:

```python
ts.stat.survival_difference(months, died, arm, at=12, reference="Chemotherapy")
```

## `survival_quantile_difference`

{{stat survival_quantile_difference}}

**Examples**

The difference of the medians, in months:

```python
ts.stat.survival_quantile_difference(months, died, arm, reference="Chemotherapy")
```

The curves do not reach their third quartile, so the width of the window is unknown and the interval is
missing. Write the width yourself. It changes the interval:

```python
windows = [3, 6, 9]
answers = [
    ts.stat.survival_quantile_difference(
        months, died, arm, reference="Chemotherapy", window=width
    )
    for width in windows
]
pd.DataFrame(answers, index=windows)[["estimate", "conf_low", "conf_high"]]
```

## `rmst`

{{stat rmst}}

**Examples**

The mean time alive during the first 18 months:

```python
ts.stat.rmst(months, died, arm, until=18, reference="Chemotherapy")
```

As a ratio:

```python
ts.stat.rmst(months, died, arm, 18, reference="Chemotherapy", measure="ratio")
```

## `proportional_hazards`

{{stat proportional_hazards}}

**Examples**

```python
columns = {"New drug": new.astype(int), "Age": os["AGE"]}
ts.stat.proportional_hazards(months, died, columns)
```

The p-values with each `transform`:

```python
scales = ["km", "rank", "identity", "log"]
tests = [
    ts.stat.proportional_hazards(months, died, columns, transform=name)
    for name in scales
]
pd.DataFrame(
    [[answer.p_value for answer in test] for test in tests],
    index=scales,
    columns=["New drug", "Age", "Together"],
)
```

## `follow_up`

{{stat follow_up}}

**Example**

```python
ts.stat.follow_up(months, died)
```

## `mean_events`

{{stat mean_events}}

**Example**

Repeated events need one row for each interval of a subject. The second subject below has events at months 3
and 7 and was observed for 12 months:

```python
subject = [1, 2, 2, 2, 3, 3, 4]
start = [0, 0, 3, 7, 0, 5, 0]
stop = [12, 3, 7, 12, 5, 10, 11]
event = [0, 1, 1, 0, 1, 0, 0]
ts.stat.mean_events(start, stop, event, subject).at(12)
```

## `recurrent_ratio`

{{stat recurrent_ratio}}

**Examples**

```python
treated = [1, 0, 0, 0, 0, 0, 1]
subject += [5, 5, 6]
start += [0, 4, 0]
stop += [4, 12, 12]
event += [1, 0, 0]
treated += [1, 1, 0]
ts.stat.recurrent_ratio(start, stop, event, treated, subject)
```

Both variances:

```python
methods = ["lwyy", "andersen-gill"]
answers = [
    ts.stat.recurrent_ratio(start, stop, event, treated, subject, method=name)
    for name in methods
]
pd.DataFrame(answers, index=methods)[["estimate", "conf_low", "conf_high", "p_value"]]
```

## `win_ratio`

{{stat win_ratio}}

**Examples**

Survival decides first. If it cannot, the change in tumor size does. A smaller tumor is better, so the
change gets a minus sign:

```python
ts.stat.win_ratio(arm, [(months, died), -os["BESTCHG"]], reference="Chemotherapy")
```

All measures:

```python
outcomes = [(months, died), -os["BESTCHG"]]
measures = ["ratio", "odds", "net benefit"]
answers = [
    ts.stat.win_ratio(arm, outcomes, reference="Chemotherapy", measure=name)
    for name in measures
]
pd.DataFrame(answers, index=measures)[["estimate", "conf_low", "conf_high", "p_value"]]
```

## `cumulative_incidence`

{{stat cumulative_incidence}}

[`ts.plot.cumulative_incidence`](../plot/cumulative_incidence.md) draws these curves.

**Examples**

In a trial of liver disease a patient dies, gets a new liver, or is still alive at the end. A transplant is a
competing event for death.

```python
liver = pd.read_csv("data/liver.csv")
years = liver["days"] / 365.25
curves = ts.stat.cumulative_incidence(
    years, liver["outcome"], liver["treatment"], cause="died", censored="alive"
)
curves["Drug"].at([2, 5, 10])
```

All patients together, with the other variance:

```python
curve = ts.stat.cumulative_incidence(
    years, liver["outcome"], cause="died", censored="alive", error="delta"
)
curve.at(5)
```

## `gray_test`

{{stat gray_test}}

**Examples**

```python
ts.stat.gray_test(
    years, liver["outcome"], liver["treatment"], cause="died", censored="alive"
)
```

With more weight on early deaths:

```python
ts.stat.gray_test(
    years, liver["outcome"], liver["treatment"], cause="died", censored="alive", rho=1
)
```

## `fine_gray`

{{stat fine_gray}}

**Example**

```python
ts.stat.fine_gray(
    years,
    liver["outcome"],
    liver["treatment"],
    cause="died",
    censored="alive",
    reference="Placebo",
)
```
