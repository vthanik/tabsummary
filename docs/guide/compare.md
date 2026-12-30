# Compare groups

Two methods compare the groups. `.compare()` estimates the **size of the difference**, with a confidence
interval. `.p_values()` adds a **hypothesis test**.

| Term | Meaning |
|---|---|
| Difference | The result in one group minus the result in the other |
| Ratio | The result in one group divided by the result in the other. 1 means no difference |
| 95% confidence interval (CI) | The range of values that are compatible with the data. If the interval of a difference includes 0, the data are also compatible with no difference |
| p-value | The probability of a difference at least this large if the groups did not really differ |

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A",
    labels={
        "AGE": "Age (years)",
        "AGEGR1": "Age group",
        "WEIGHTBL": "Weight (kg)",
        "SEX": "Sex",
    },
)
overview = safety.counts(
    adae,
    flags={"Any adverse event": {}, "Severe": {"AESEV": "SEVERE"}},
    where={"TRTEMFL": "Y"},
)
```

## Estimate the difference

Name the reference group:

```python
overview.compare("Placebo")
```

**The reference group is always subtracted.** A difference of 11.9 for the low dose means that its
percentage is 11.9 percentage points higher than with placebo. Without a name, the first group is the
reference.

### What the default calculates

You did not name a method, so the table shows the difference of two percentages with the Newcombe
interval. The footnote below the table always names the method. `method` selects another one:

```python
overview.compare("Placebo", method="miettinen-nurminen")
```

All methods give the same difference. Only the interval changes, here for `Any adverse event` with the high
dose:

| `method` | Result | Typical use |
|---|---|---|
| `"newcombe"` | 18.9 (7.7, 29.5) | The default. Accurate, also in small groups |
| `"miettinen-nurminen"` | 18.9 (8.1, 29.8) | Common in clinical trials, especially for non-inferiority |
| `"wald"` | 18.9 (8.4, 29.4) | The simple normal approximation. Inaccurate for small groups and rare events |
| `"wald corrected"` | 18.9 (7.1, 30.6) | The same with a continuity correction |
| `"agresti-caffo"` | 18.9 (7.5, 28.9) | A simple correction for small groups |
| `"exact"` | 18.9 (5.8, 30.1) | Very small groups. Wider than the others |

The default depends on the result in the cell:

| Result in the cell | Default comparison |
|---|---|
| Percentage | Difference of percentages, Newcombe interval |
| Mean | Difference of means, t distribution with unequal variances |
| Median | Difference of medians (Hodges-Lehmann) |
| Geometric mean | Ratio of geometric means, t distribution on the log scale |
| Time to an event | Hazard ratio of a Cox model |

[All methods, for each measure](../reference/compare.md#method-the-method-of-the-interval)

### Choose another measure

Name the measure to get a ratio:

```python
overview.compare("Placebo", "risk ratio (ci)")
```

| Measure | Result |
|---|---|
| default | The difference with its confidence interval |
| `"risk ratio (ci)"` | The ratio of two percentages |
| `"odds ratio (ci)"` | The ratio of two odds |
| `"mean ratio (ci)"` | The ratio of two geometric means, usual for drug concentrations |
| `"standardized difference"` | The difference in units of the SD, without a p-value. Many journals ask for it in the baseline table. Values above 0.1 are often taken as a sign of imbalance |
| `"hazard ratio (ci)"` | For [time-to-event data](survival.md) |
| A list, for example `["difference (ci)", "risk ratio (ci)"]` | All measures in the list |

`place="below"` shows the comparison below each row instead of in a separate column:

```python
overview.compare("Placebo", ["difference (ci)", "risk ratio (ci)"], place="below")
```

`groups` compares only some of the groups with the reference, for example only the high dose with
`groups=["High Dose"]`. `confidence=0.90` gives 90% confidence intervals.

## Add p-values

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)").p_values()
```

Without a test name, the default depends on the statistic in the cell:

| Statistic in the cell | Two groups | Three groups or more |
|---|---|---|
| Mean | Welch t test | Analysis of variance |
| Geometric mean without a mean or median, or `mean ratio (ci)` | Welch t test on the logarithms | Analysis of variance on the logarithms |
| Median only | Wilcoxon rank sum test | Kruskal-Wallis test |
| Percentage | Chi-square test | Chi-square test |
| Time to event | Log-rank test | Log-rank test |

The footnotes name the test that was used. The package never chooses a test from the data, for example
after a test for normality, because this can distort the p-values.

## Choose the test

Use one test for all rows, or a dictionary with one test per column:

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)").p_values(
    {"WEIGHTBL": "wilcoxon", "SEX": "fisher"}
)
```

| Test | Typical use |
|---|---|
| `"t test"` | Means of two groups |
| `"anova"` | Means of three groups or more |
| `"wilcoxon"`, `"kruskal-wallis"` | Skewed or ordinal values |
| `"chi-square"` | Percentages in large groups |
| `"fisher"` | Percentages with small expected counts, below 5 |
| `"trend"` | A binary outcome in ordered groups, such as increasing doses |

If the expected counts are too small for the chi-square test, a footnote says so.

## Estimates with p-values

After `.compare()`, `.p_values()` tests each comparison separately:

```python
overview.compare("Placebo").p_values("fisher")
```

## Stars and letters

Some journals ask for stars behind small p-values. A footnote explains them:

```python
overview.compare("Placebo").p_values(stars=True)
```

Tables of means often show letters instead. Groups in a row that share a letter do not differ
significantly:

```python
safety.summary(["AGE", "WEIGHTBL"]).stats("mean (sd)").p_values("anova", letters="tukey")
```

| Code | Result |
|---|---|
| `.p_values(stars=True)` | `*` for p < 0.05, `**` for p < 0.01, `***` for p < 0.001 |
| `.p_values(stars=[0.1, 0.05, 0.01])` | Stars with your own limits |
| `.compare("Placebo", "difference (ci){stars}")` | Stars behind the difference, without a column of p-values |
| `.p_values("anova", letters="tukey")` | Letters from the Tukey test of all pairs |

[Examples of stars](../reference/p_values.md#stars-mark-small-p-values),
[examples of letters](../reference/p_values.md#letters-which-means-differ)

## Adjust for other variables

`strata` compares the groups within each stratum, for example within each study site, and combines the
results:

```python
overview.compare("Placebo", "risk ratio (ci)", strata=["AGEGR1"]).p_values()
```

`adjust` adds covariates to a model, such as the baseline value. The efficacy analysis below uses the
efficacy population and the planned treatment:

```python
adqs = pd.read_csv("data/adqs.csv")  # a cognitive score, lower is better
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"EFFFL": "Y"})
efficacy.over_time(
    adqs, {"CHG": "Change from baseline"}, time="AVISIT",
    levels={"AVISIT": ["Week 24"]},
).stats("mean (sd)").compare("Placebo", adjust=["BASE"]).p_values()
```

With several tests, such as the vital signs, name their column in `within`. Each test and visit has its own
model:

```python
advs = pd.read_csv("data/advs.csv")
safety.over_time(
    advs, {"CHG": "Change from baseline"}, time="AVISIT", within="PARAM", at="Week 24"
).stats("mean (sd)").compare("Placebo", adjust=["BASE"]).p_values()
```

## Compare within subgroups

`.subgroups()` repeats one comparison in each subgroup:

```python
itching = safety.counts(
    adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y", "AEDECOD": "Pruritus"}
)
itching.compare("Placebo", groups=["High Dose"]).subgroups(
    ["SEX", "AGEGR1"], interaction=True
)
```

The p-value for interaction tests whether the effect differs between the subgroups. A small p-value in a
single subgroup is weak evidence, because with many subgroups some are small by chance.

Use columns that describe the subjects, such as sex or age group. The grouping column itself raises an
error, because each subgroup would then contain only one group:

```{.python .error}
itching.compare("Placebo", groups=["High Dose"]).subgroups("TRT01A")
```

## Adjust for multiple testing

```python
overview.compare("Placebo").p_values("fisher", correct_for="holm", family="all")
```

`family` defines which tests are adjusted together: `"groups"` for the comparisons within a row, `"rows"`
for the rows within a column, or `"all"`. `"dunnett"` and `"tukey"` are available for means, including the
adjusted means of a linear model: see [an example](../reference/p_values.md#correct_fordunnett-means-against-one-group).

## Run a single test

Every method is also a function in `ts.stat`. It takes the values and returns the complete result:

```python
high = adsl.query("TRT01A == 'High Dose'")["WEIGHTBL"]
placebo = adsl.query("TRT01A == 'Placebo'")["WEIGHTBL"]
ts.stat.t_test(high, placebo)
```

To find a function by its name in SAS or R, see [SAS and R equivalents](names.md).

## Default methods

| Result | Default method | Alternative |
|---|---|---|
| Interval of a percentage | Wilson | `.stats(percent_ci="exact")` for Clopper-Pearson, and others |
| Interval of a difference in percentages | Newcombe | `.compare("Placebo", method="wald")` |
| Interval of a risk ratio or odds ratio | Normal approximation on the log scale | `.compare("Placebo", "odds ratio (ci)", method="exact")` |
| Interval of a difference in means | t distribution, unequal variances | `.compare("Placebo", equal_variances=True)` |
| Percentiles | empirical distribution function with averaging (SAS definition 5, R type 2) | none |

Two defaults differ from R. R applies a continuity correction to the chi-square test of a 2 by 2 table
(`correct = TRUE`), while SAS and this package do not. R also uses another definition of quartiles, so
they can differ in small groups.
