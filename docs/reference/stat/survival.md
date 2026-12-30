# Survival

Time to an event, with censoring. For tables and figures, see [`ts.survival`](../survival.md) and
[`ts.plot.survival`](../plot/survival.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
os = adtte.query("PARAMCD == 'OS'").merge(adsl, on="USUBJID")
```

The column `CNSR` is 1 for a censored subject, so the event is `CNSR == 0`. The time is in months.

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

## `life_table`

{{stat life_table}}

**Example**

```python
ts.stat.life_table(months[new], died[new], breaks=range(0, 30, 6))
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

## `log_rank_one_sample`

{{stat log_rank_one_sample}}

**Example**

Is survival with the new drug different from a known median of 12 months?

```python
ts.stat.log_rank_one_sample(months[new], died[new], median=12)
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

## `survival_difference`

{{stat survival_difference}}

**Example**

The difference in survival at 12 months:

```python
ts.stat.survival_difference(months, died, arm, at=12, reference="Chemotherapy")
```

## `survival_quantile_difference`

{{stat survival_quantile_difference}}

**Example**

The difference of the medians, in months:

```python
ts.stat.survival_quantile_difference(months, died, arm, reference="Chemotherapy")
```

## `rmst`

{{stat rmst}}

**Example**

The mean time alive during the first 18 months:

```python
ts.stat.rmst(months, died, arm, until=18, reference="Chemotherapy")
```

## `proportional_hazards`

{{stat proportional_hazards}}

**Example**

```python
ts.stat.proportional_hazards(
    months, died, {"New drug": new.astype(int), "Age": os["AGE"]}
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

**Example**

```python
treated = [1, 0, 0, 0, 0, 0, 1]
subject += [5, 5, 6]
start += [0, 4, 0]
stop += [4, 12, 12]
event += [1, 0, 0]
treated += [1, 1, 0]
ts.stat.recurrent_ratio(start, stop, event, treated, subject)
```

## `win_ratio`

{{stat win_ratio}}

**Example**

Survival decides first. If it cannot, the change in tumor size does. A smaller tumor is better, so the
change gets a minus sign:

```python
ts.stat.win_ratio(arm, [(months, died), -os["BESTCHG"]], reference="Chemotherapy")
```

## `cumulative_incidence`

{{stat cumulative_incidence}}

**Example**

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

## `gray_test`

{{stat gray_test}}

**Example**

```python
ts.stat.gray_test(
    years, liver["outcome"], liver["treatment"], cause="died", censored="alive"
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
