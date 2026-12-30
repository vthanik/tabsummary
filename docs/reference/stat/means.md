# Means

Tests and confidence intervals for means. For the same tests in a table, see
[`.compare()`](../compare.md) and [`.p_values()`](../p_values.md).

The examples on this page use these data:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adpp = pd.read_csv("data/adpp.csv")
adqs = pd.read_csv("data/adqs.csv")

high = adsl.query("TRT01A == 'High Dose'")["WEIGHTBL"]
placebo = adsl.query("TRT01A == 'Placebo'")["WEIGHTBL"]
groups = {name: values for name, values in adsl.groupby("TRT01A")["WEIGHTBL"]}
```

## `t_test`

{{stat t_test}}

**Examples**

The difference of two means, the first group minus the second:

```python
ts.stat.t_test(high, placebo)
```

The same subjects twice, here the ADAS-Cog score at Week 24 and at baseline:

```python
week_24 = adqs.query("AVISIT == 'Week 24'")
ts.stat.t_test(week_24["AVAL"], week_24["BASE"], paired=True)
```

One group against a fixed value:

```python
ts.stat.t_test(placebo, mean=65)
```

Noninferiority: is the mean of the high dose not lower than that of placebo by 5 kg or more?

```python
ts.stat.t_test(high, placebo, not_worse_by=5, higher_is_better=True)
```

## `mean_ci`

{{stat mean_ci}}

**Example**

```python
ts.stat.mean_ci(placebo)
```

## `median_ci`

{{stat median_ci}}

**Example**

```python
ts.stat.median_ci(placebo)
```

## `sd_ci`

{{stat sd_ci}}

**Example**

```python
ts.stat.sd_ci(placebo)
```

## `geometric_mean_ci`

{{stat geometric_mean_ci}}

**Example**

```python
cmax = adpp.loc[adpp["PARAMCD"] == "CMAX", ["USUBJID", "AVAL"]].merge(adsl)
ts.stat.geometric_mean_ci(cmax["AVAL"])
```

## `geometric_mean_ratio`

{{stat geometric_mean_ratio}}

**Example**

Cmax of the high dose divided by that of the low dose, with a 90% interval:

```python
ts.stat.geometric_mean_ratio(
    cmax.query("TRT01A == 'High Dose'")["AVAL"],
    cmax.query("TRT01A == 'Low Dose'")["AVAL"],
    confidence=0.90,
)
```

## `anova`

{{stat anova}}

**Example**

`groups` holds the weights of each treatment group, by name.

```python
ts.stat.anova(groups)
```

## `welch_anova`

{{stat welch_anova}}

**Example**

```python
ts.stat.welch_anova(groups)
```

## `equal_variances`

{{stat equal_variances}}

**Example**

```python
ts.stat.equal_variances(groups, "levene")
```

## `effect_size`

{{stat effect_size}}

**Examples**

```python
ts.stat.effect_size(high, placebo)
```

With the correction for small groups:

```python
ts.stat.effect_size(high, placebo, "hedges")
```

## `standardized_difference`

{{stat standardized_difference}}

**Example**

```python
ts.stat.standardized_difference(high, placebo)
```

## `normality`

{{stat normality}}

**Examples**

```python
ts.stat.normality(placebo)
```

```python
ts.stat.normality(placebo, "anderson-darling")
```
