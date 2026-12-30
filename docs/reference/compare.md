{{signature}}

## See also

| | |
|---|---|
| [`Result.p_values`](p_values.md) | Add p-values |
| [`Result.subgroups`](subgroups.md) | Repeat a comparison in subgroups |
| [`plot.forest`](plot/forest.md) | Forest plot: estimates with their intervals |
| [Compare groups](../guide/compare.md) | User guide |

## Parameters

`to`
:   Reference group, as it appears in the heading of the table. Each result is the other group minus
    the reference, or divided by it, so a difference of -5 means that the other group is 5 lower.

    - `"all pairs"`: compares every group with every other.
    - The name of one of your groups, for example `"Placebo"`. Case matters.
    - Left out: the first group of the table. Set the order with `levels` when you make the table.

`measure`
:   Measure of the difference between the groups. `(ci)` adds the confidence interval, and `(se)` the
    standard error, which ratios do not have. [Example](#se-the-standard-error). A list, such as
    `["difference (ci)", "risk ratio (ci)"]`, gives a column for each. By default, each row gets the
    measure that fits it, the first of each list below. `{stars}` adds stars for a small p-value,
    [with an example](#stars-stars-behind-the-difference). For your own form, write the numbers in braces,
    for example `"{difference:.0f} [{low:.0f} to {high:.0f}]"`. A label in front, as in `.stats()`, is not
    possible: change the heading with [`.texts()`](#another-heading-for-the-measure).

    Percentages:

    - `"difference (ci)"`: difference of the percentages, in percentage points.
    - `"risk ratio (ci)"`: ratio of the percentages.
    - `"odds ratio (ci)"`: ratio of the odds.
    - `"standardized difference"`: also for categories with several values.

    Numbers, [with an example](#measure-for-numbers):

    - `"difference (ci)"`: difference of the means. The table must show `mean`.
    - `"median difference (ci)"`: Hodges-Lehmann estimate. The table must show `median`.
    - `"mean ratio (ci)"`: ratio of the geometric means. The table must show `geometric mean`.
      The p-value is calculated on the logarithms, as the interval is.
    - `"standardized difference"`: difference of the means in units of the SD.
    - `"adjusted mean (se)"` or `"adjusted mean (ci)"`: what stands beside the adjusted mean of each
      group, with `adjust` or `strata`. Name a difference too.
      [Example](#adjust-an-adjusted-comparison).

    Time to an event, [with an example](#measure-for-time-to-an-event):

    - `"hazard ratio (ci)"`: a value below 1 means that the event occurs later or less often.
    - `"difference at 12 (ci)"`: difference of the percentages without the event at a time that you
      choose, here 12.
    - `"mean time difference to 24 (ci)"`, `"mean time ratio to 24 (ci)"`: restricted mean survival
      time up to a time that you choose, here 24. Use it for hazards that are not proportional.
      The time is a number without a unit, in the unit of the table.
    - `"median difference (ci)"`, `"q1 difference (ci)"`, `"q3 difference (ci)"`: difference of the
      medians or of the quartiles of two curves.

    Rates, [with an example](#measure-for-rates):

    - `"rate ratio (ci)"`
    - `"rate difference (ci)"`

    In [`ts.counts`](counts.md) each row is compared, also a severity inside a term. Not available
    with `unit` if a subject has several rows. `sort="effect"` puts the largest difference first.

`groups`
:   One group, or a list of groups, to compare with the reference, for example `groups="High Dose"` or
    `groups=["High Dose"]`. The other groups stay in the table without a comparison. A group from `pool`
    also works. Default: all groups.

`place`
:   Position of the comparisons.

    - `"beside"`: in new columns at the right. Default for percentages and numbers.
    - `"below"`: in new rows below the results of each group. Default for the time to an event.

    If `by` names two columns, such as `by=["SEX", "TRT01A"]`, the groups are compared within women
    and within men. [Example](#two-columns-in-by).

`strata`
:   Columns for a stratified analysis, for example `strata=["STAGE"]`. Usually, these are the
    stratification factors of the randomization. Subjects are compared within the same stratum, and
    the results are combined. Each value of a column is a stratum, so do not use a column with many
    values, such as age.

    - Percentages: Mantel-Haenszel.
    - Time to an event: stratified Cox model.
    - Means: linear model with the strata as factors.
    - Medians: not compared. A note says so if the table also has means. A table with medians only
      raises an error.
    - Rates: not available, raises an error.

    The same column cannot be in both `strata` and `adjust`. Different columns can:
    [Example](#strata-and-adjust-together).

`adjust`
:   Columns to adjust for in a model, for example `adjust=["AGE", "STAGE"]`.

    - Means: linear model (analysis of covariance). The table also shows the adjusted means.
    - Percentages: logistic model. The result is an odds ratio.
    - Time to an event: Cox model. The result is a hazard ratio.
    - Medians and rates: not available, raises an error.

    A text column is a factor, a numeric column is a covariate with a linear effect. For numeric
    codes, such as the sites 701 and 702, use `strata`, or list the values in `levels`.

    A `*` adds two columns and their interaction, for example `"BASE*SEX"`, and with
    [`ts.mmrm()`](#methodtsmmrm-a-mixed-model-for-all-visits) `"BASE*AVISIT"`, the baseline score and the
    visit. The note names the interaction. To see its effect, use [`ts.model`](model.md).

`method`
:   Method for the confidence interval, and for some measures also for the estimate. The first
    method of each line is the default.

    - Difference of percentages: `"newcombe"`, `"newcombe corrected"`, `"miettinen-nurminen"`,
      `"mee"`, `"wald"`, `"wald corrected"`, `"agresti-caffo"`, `"hauck-anderson"`, `"exact"`,
      `"exact plain"`.
    - Difference of percentages with `strata`: `"mantel-haenszel"`, `"miettinen-nurminen"`,
      `"miettinen-nurminen cmh weights"`, `"newcombe"`, `"minimum risk"`, `"minimum risk
      uncorrected"`, `"summary score"`.
    - Risk ratio: `"log"`, `"miettinen-nurminen"`, `"koopman"`. With `strata`, there is only one
      method.
    - Odds ratio: `"log"`, `"exact"`, `"mid-p"`, `"miettinen-nurminen"`. With `strata`:
      `"mantel-haenszel"`, `"exact"`.
    - Median difference: `"asymptotic"`, `"exact"`.
    - Rate ratio: `"log"`, `"exact"`, `"exact by likelihood"`, `"mid-p"`.
    - Rate difference: `"miettinen-nurminen"`, `"normal"`.

    Use the method that your analysis plan names. Exact methods are for small counts and give wider
    intervals. `"miettinen-nurminen"` is common in non-inferiority trials. If the method has a test
    of its own, such as `"wald"`, a following `.p_values()` uses it, so that interval and p-value
    agree.

    One name applies to each measure that has a method of this name. The other measures keep their
    default, and the notes name the method of each. Two other forms:

    - A dictionary with a method for each measure, for example `method={"odds ratio": "exact"}`.
    - `method=ts.mmrm()`: one model over all visits, for a table of [`ts.over_time`](over_time.md).
      Its options are `covariance` and `df`, see [`ts.mmrm`](model_options.md#mmrm).

`confidence`
:   Confidence level of the comparisons, between 0 and 1: `confidence=0.90` gives 90% intervals.
    Default: the level of the table, which is 0.95 unless you changed it. The intervals of the
    single groups do not change.

`options`
:   Further options, passed by name. Each applies to one kind of table. A name that is not in this list
    raises an error. A paired comparison, for example of two visits of the same subjects, is not
    possible here: use [`ts.stat.t_test`](stat/means.md) with `paired=True`.

    - `of`: compare only one column of the table, for example `of="WEIGHTBL"`, or a list of columns.
      [Example](#of-one-column-only).
    - `equal_variances=True`: pooled variance for a difference in means, as in the classical t test.
      Default: separate variances (Welch). A following `.p_values()` uses the same.
      [Example](#equal_variances-the-classical-t-interval).
    - `not_worse_by` with `higher_is_better`: non-inferiority margin for a difference of
      means or percentages. It changes the p-value of `.p_values()`, not the interval.
      [Example](#not_worse_by-and-equal_within-non-inferiority-and-equivalence).
    - `equal_within=(-0.1, 0.1)`, or `0.1` for the same margin on both sides: equivalence margins for
      a difference of means or percentages, here 10 percentage points.
    - `ties`: tied events in the Cox model, `"efron"` (default), `"breslow"` (the default in SAS),
      `"exact"` or `"discrete"`. [Example](#ties-tied-event-times).
    - `use`: groups in the model, with `adjust` or `strata`. `"all groups"` fits one model,
      `"compared groups"` one for each pair. [Example](#use-the-groups-in-the-model).
    - `window`: width of the time window for the interval of a difference of medians or quartiles, for
      example `window=6`. Without it, the width comes from the quartiles of each group. Use it if a
      curve does not reach the third quartile. [Example](#measure-for-time-to-an-event).
    - `weights`: weights of the categories in adjusted means. `"equal"` or `"observed"`, their
      frequency. [Example](#weights-weights-of-the-adjusted-means).

## Examples

The examples use two trials. `adsl` and related data frames come from a public CDISC study with
the groups `Placebo`, `Low Dose` and `High Dose`. `cancer` is a simulated trial with the groups
`Chemotherapy` and `New drug`.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
cancer = ts.subject_data(
    pd.read_csv("data/cancer_adsl.csv"),
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)
```

### `to`: choose the reference group

The reference group is the name of a group in your data. In the first trial it is `"Placebo"`:

```python
events = safety.counts(
    adae, flags={"Any adverse event": {}, "Severe": {"AESEV": "SEVERE"}}
)
events.compare("Placebo")
```

In the cancer trial it is `"Chemotherapy"`:

```python
response = cancer.summary(flags={"Response": {"BOR": ["CR", "PR"]}})
response.compare("Chemotherapy")
```

The result is always the other group minus the reference. If you swap the groups, the sign
changes:

```python
response.compare("New drug")
```

By default, the first group of the table is the reference:

```python
events.compare()
```

### `"all pairs"`: all pairwise comparisons

`"all pairs"` is a fixed value, not the name of a group:

```python
events.compare("all pairs")
```

### `groups=`: select comparisons

```python
events.compare("Placebo", groups=["High Dose"])
```

### `measure`: choose the measure

`measure` is the second parameter. By default, the comparison is a difference with its 95%
confidence interval. For percentages, the difference is in percentage points.

A risk ratio is the percent in one group divided by the percent in the other. 1 means no
difference:

```python
events.compare("Placebo", "risk ratio (ci)", groups=["High Dose"])
```

An odds ratio is the ratio of the odds, the number of subjects with the event divided by the
number without it:

```python
events.compare("Placebo", "odds ratio (ci)", groups=["High Dose"])
```

Without `(ci)`, the confidence interval is left out:

```python
events.compare("Placebo", "difference")
```

A list gives several measures:

```python
events.compare("Placebo", ["difference (ci)", "risk ratio (ci)"], groups=["High Dose"])
```

### Another heading for the measure

`.texts()` after `.compare()` changes the heading:

```python
events.compare("Placebo", "risk ratio (ci)", groups=["High Dose"]).texts(
    {"Risk ratio": "RR"}
)
```

### `(se)`: the standard error

`"difference (se)"` shows the standard error instead of the confidence interval:

```python
events.compare("Placebo", "difference (se)")
```

It has one decimal more than the difference. `.precision(se=".3f")` changes that.

A ratio has no standard error in the table. The one that SAS (PROC LOGISTIC, PROC PHREG) and the R package
`broom` report belongs to the logarithm of the ratio, so it would be misleading beside the ratio. Use
`(ci)`. For calculations, the data frame has the standard error of the logarithm:

```python
events.compare("Placebo", "odds ratio (ci)").tables["comparisons"][
    ["level", "group", "estimate", "log_std_error"]
]
```

### `{stars}`: stars behind the difference

The stars belong to the p-value that `.p_values()` would show. A footnote names the test:

```python
events.compare("Placebo", "difference (ci){stars}")
```

For your own limits, or to show the p-values too, add `.p_values(stars=[0.1, 0.05, 0.01])`.

### `measure` for numbers

For a mean, the default is the difference of the means:

```python
safety.summary({"WEIGHTBL": "Weight (kg)"}).stats("mean (sd)").compare("Placebo")
```

For a median, it is the Hodges-Lehmann estimate: the median of the differences between all pairs
of subjects from the two groups.

```python
safety.summary({"WEIGHTBL": "Weight (kg)"}).stats("median (q1, q3)").compare(
    "Placebo", "median difference (ci)"
)
```

For a geometric mean, it is a ratio. This is common for laboratory values and drug
concentrations:

```python
adlb = pd.read_csv("data/adlb.csv")
alt = safety.summary(
    adlb, {"AVAL": "ALT (U/L)"}, where={"PARAMCD": "ALT", "AVISIT": "Week 24"}
)
alt.stats("geometric mean (geometric cv)").compare("Placebo", "mean ratio (ci)")
```

The standardized difference is the difference divided by the SD. Many journals ask for it in the
baseline table. Values above 0.1 are often taken as a sign of imbalance.

```python
safety.summary({"AGE": "Age (years)", "SEX": "Sex"}).stats("mean (sd)").compare(
    "Placebo", "standardized difference"
)
```

### `measure` for time to an event

The default is the hazard ratio. A value below 1 means that the event occurs later than in the
reference group.

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
survival = cancer.survival(
    adtte,
    time={"AVAL": "Survival (months)"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
).stats(["events", "median (ci)"])
survival.compare("Chemotherapy", "hazard ratio (ci)")
```

Other measures require a time, which you write in the name. Here, `difference at 12` compares the
percentages without the event at month 12. `mean time difference to 24` and `mean time ratio to 24`
compare the restricted mean survival time up to month 24:

```python
survival.compare(
    "Chemotherapy",
    [
        "difference at 12 (ci)",
        "mean time difference to 24 (ci)",
        "mean time ratio to 24 (ci)",
    ],
)
```

Choose a time before the end of the follow-up. If no subject of a group was followed for that long, the
cell shows `NE` and a note gives the reason.

The difference of the medians says how much later half of the subjects have the event. `q1 difference`
and `q3 difference` do the same for the times by which 25% and 75% have had it:

```python
survival.compare("Chemotherapy", ["median difference (ci)", "q1 difference (ci)"])
```

The interval is the one of Kosorok (1999). It does not assume proportional hazards. It is
calculated from the number of events near the median, so it is only approximate in small groups. If the curve of a
group does not reach the median, the cell shows `NE`. If it does not reach the third quartile, only the
interval is missing. Then set the width of the time window around the median yourself, here three months
on each side:

```python
survival.compare("Chemotherapy", "median difference (ci)", window=3)
```

The default width is the one of the article: twice the distance between the quartiles, divided by the fifth
root of the number of subjects. For the first quartile it often reaches below time 0. The interval is then
too wide: in a simulation of ours, the 95% interval contained the true difference in 99.6% of the trials.
Set a smaller `window` for `"q1 difference (ci)"`.

The p-value of `.p_values()` remains the log-rank test, which compares the whole curves.

### `measure` for rates

A rate is the number of events per 100 years of treatment. Two rates are compared as a ratio or
a difference:

```python
rates = safety.counts(
    adae,
    flags={"Severe adverse events": {"AESEV": "SEVERE"}},
    time_at_risk="TRTDURD",
    time_unit="days",
).stats(categories="event rate")
rates.compare(
    "Placebo", ["rate ratio (ci)", "rate difference (ci)"], groups=["High Dose"]
)
```

### `place=`: the position of the comparison

By default, the comparison is placed beside the groups:

```python
events.compare("Placebo", place="beside")
```

```python
events.compare("Placebo", place="below")
```

For the time to an event, the default is below. `"beside"` changes it:

```python
survival.compare("Chemotherapy", place="beside")
```

### Two columns in `by=`

The groups of the second column are compared within each value of the first, here the doses
within women and within men:

```python
by_sex = ts.subject_data(
    adsl,
    id="USUBJID",
    by=["SEX", "TRT01A"],
    where={"SAFFL": "Y"},
    levels={"SEX": {"Women": "F", "Men": "M"}, "TRT01A": ["Placebo", "High Dose"]},
)
weight = by_sex.summary({"WEIGHTBL": "Weight (kg)"}).stats("mean (sd)")
weight.compare("Placebo")
```

```python
weight.compare("Placebo", place="below")
```

### `confidence=`: the confidence level

```python
events.compare("Placebo", confidence=0.90)
```

### `strata=`: a stratified comparison

A stratum is a subset of the subjects, such as a disease stage. The groups are compared within
each stratum, and the results are combined:

```python
response.compare("Chemotherapy", "odds ratio (ci)", strata=["STAGE"])
```

```python
survival.compare("Chemotherapy", strata=["STAGE", "ECOG"])
```

A stratum with subjects of one group only does not count. A note gives the number of these strata. If there
are many, use fewer columns, or group the values with `levels`.

### `strata=` and `adjust=` together

| Table | Model |
|---|---|
| Percentages | Logistic model with all columns, odds ratio |
| Time to an event | Cox model with the covariates of `adjust`, stratified by the columns of `strata` |
| Means | Linear model with all columns |

```python
survival.compare("Chemotherapy", strata=["STAGE"], adjust=["AGE"])
```

### `adjust=`: an adjusted comparison

The change of a score depends on the baseline score, `BASE`. An analysis of covariance compares
the groups as if all subjects had the same baseline score:

```python
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
change = efficacy.over_time(
    adqs,
    {"CHG": "Change from baseline"},
    time="AVISIT",
    levels={"AVISIT": ["Week 24"]},
    labels={"BASE": "baseline score", "SITEGR1": "site group"},
).stats(["n", "mean (sd)"])
change.compare("Placebo", adjust=["BASE"])
```

The adjusted means have their standard error in brackets. `"adjusted mean (ci)"` shows the confidence
interval instead. The row stands below the other statistics:

```python
change.compare(
    "Placebo", ["adjusted mean (ci)", "difference (ci)"], adjust=["BASE"]
)
```

For yes or no, the adjusted measure is an odds ratio, and for the time to an event a hazard
ratio:

```python
response.compare("Chemotherapy", adjust=["AGE", "STAGE"])
```

```python
survival.compare("Chemotherapy", adjust=["AGE", "STAGE"])
```

### Several comparisons in one table

Each call of `.compare()` adds its own columns:

```python
response.compare("Chemotherapy", "odds ratio (ci)").compare(
    "Chemotherapy", "odds ratio (ci)", adjust=["AGE", "STAGE"]
)
```

### `use=`: the groups in the model

`"all groups"`, the default, fits one model to all groups:

```python
change.compare("Placebo", adjust=["BASE"], use="all groups")
```

`"compared groups"` fits a separate model to each pair:

```python
change.compare("Placebo", adjust=["BASE"], use="compared groups")
```

### `weights=`: weights of the adjusted means

`"equal"`, the default, gives each category of the site the same weight in the adjusted means:

```python
change.compare("Placebo", adjust=["BASE", "SITEGR1"], weights="equal")
```

`"observed"` weights the categories by their frequency, as the option `OM` in SAS:

```python
change.compare("Placebo", adjust=["BASE", "SITEGR1"], weights="observed")
```

### `of=`: one column only

```python
both = safety.summary({"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"}).stats(
    "mean (sd)"
)
both.compare("Placebo", of="WEIGHTBL", groups=["High Dose"])
```

### `equal_variances=`: the classical t interval

By default, the two groups may have different variances (Welch). `True` assumes equal variances:

```python
both.compare("Placebo", equal_variances=True, groups=["High Dose"])
```

A subsequent `.p_values()` uses the classical t test:

```python
both.compare("Placebo", equal_variances=True, groups=["High Dose"]).p_values()
```

### `not_worse_by=` and `equal_within=`: non-inferiority and equivalence

In a non-inferiority trial, the new drug may be worse by no more than a margin, which the
protocol defines. For percentages the margin is a proportion, so `0.1` means 10 percentage points.
`higher_is_better=True` is for a favorable outcome such as a response, and `False` for an
unfavorable one such as an adverse event:

```python
response.compare("Chemotherapy", not_worse_by=0.1, higher_is_better=True).p_values()
```

A small p-value indicates non-inferiority. The test is one-sided, so compare the p-value with
0.025. This is equivalent to a lower limit of the 95% confidence interval above -10.

The margin applies only to `.p_values()` without the name of a test. A named test, such as
`.p_values("fisher")`, tests for any difference and ignores the margin. The note names the test.

`equal_within` tests for equivalence within two margins. Compare the p-value with 0.05. The
corresponding confidence interval has a level of 90%:

```python
response.compare(
    "Chemotherapy", equal_within=(-0.1, 0.1), confidence=0.90
).p_values()
```

For means, the margin has the unit of the values. `change` is the table from the section on `adjust`.
Its values are scores where a higher value is worse, and the margin here is 2 points:

```python
change.compare(
    "Placebo", adjust=["BASE"], not_worse_by=2, higher_is_better=False
).p_values()
```

With `adjust`, `strata` or `ts.mmrm()`, the test uses the adjusted means. If a table has means and
percentages, `of` names the column that the margin applies to.

### `ties=`: tied event times

`ties` applies to the hazard ratio. The default is `"efron"`. `"breslow"` is the default in SAS.
`"exact"` and `"discrete"` have the same meaning as in SAS; the method that R calls `"exact"` is
`"discrete"`:

```python
survival.compare("Chemotherapy", ties="efron").precision(ratio=".4f")
```

```python
survival.compare("Chemotherapy", ties="breslow").precision(ratio=".4f")
```

```python
survival.compare("Chemotherapy", ties="exact").precision(ratio=".4f")
```

```python
survival.compare("Chemotherapy", ties="discrete").precision(ratio=".4f")
```

### `method=`: the method of the interval

Use `method` if your analysis plan specifies another method. The defaults are `"newcombe"` for a
difference, `"log"` for a ratio, and `"mantel-haenszel"` with `strata`. This table uses the
exact method:

```python
response.compare("Chemotherapy", method="exact")
```

All methods for the difference of two percentages. The helper function `try_all` creates a table
for each method and returns the last cell of its first row:

```python
def try_all(methods, measure, **more):
    cells = []
    for name in methods:
        table = response.compare("Chemotherapy", measure, method=name, **more)
        cells.append(table.frame.iloc[0, -1])
    return pd.DataFrame({"method=": methods, measure: cells})

methods = ["newcombe", "newcombe corrected", "miettinen-nurminen", "mee"]
methods += ["wald", "wald corrected", "agresti-caffo", "hauck-anderson"]
methods += ["exact", "exact plain"]
try_all(methods, "difference (ci)")
```

For a risk ratio:

```python
try_all(["log", "miettinen-nurminen", "koopman"], "risk ratio (ci)")
```

For an odds ratio:

```python
try_all(["log", "exact", "mid-p", "miettinen-nurminen"], "odds ratio (ci)")
```

With `strata`, the difference has its own methods:

```python
methods = ["mantel-haenszel", "miettinen-nurminen", "miettinen-nurminen cmh weights"]
methods += ["newcombe", "minimum risk", "minimum risk uncorrected", "summary score"]
try_all(methods, "difference (ci)", strata=["STAGE"])
```

The odds ratio has two:

```python
try_all(["mantel-haenszel", "exact"], "odds ratio (ci)", strata=["STAGE"])
```

For the median difference: `"asymptotic"`, the default, and `"exact"` for small groups:

```python
site = ts.summary(
    adsl[adsl["USUBJID"].str.startswith("01-718")],
    {"WEIGHTBL": "Weight (kg)"},
    by="TRT01A",
    levels={"TRT01A": ["Placebo", "High Dose"]},
).stats("median (q1, q3)")
site.compare("Placebo", method="exact")
```

For a rate ratio, there are four methods. The default is `"log"`:

```python
methods = ["log", "exact", "exact by likelihood", "mid-p"]
cells = []
for name in methods:
    table = rates.compare(
        "Placebo", "rate ratio (ci)", groups=["High Dose"], method=name
    )
    cells.append(table.frame.iloc[0, -1])
pd.DataFrame({"method=": methods, "rate ratio (ci)": cells})
```

For a rate difference: `"miettinen-nurminen"`, the default, and `"normal"`:

```python
rates.compare("Placebo", "rate difference (ci)", groups=["High Dose"], method="normal")
```

### `method={...}`: a method for each measure

```python
response.compare(
    "Chemotherapy",
    ["difference (ci)", "odds ratio (ci)"],
    method={"difference": "miettinen-nurminen", "odds ratio": "exact"},
)
```

A method that only one measure has changes only this one. Here the odds ratio keeps `"log"`:

```python
response.compare("Chemotherapy", ["difference (ci)", "odds ratio (ci)"], method="wald")
```

### `method=ts.mmrm()`: a mixed model for all visits

A mixed model for repeated measures (MMRM) uses all visits of a subject together. The interaction of
the baseline score with the visit, `BASE*AVISIT`, allows a different effect of the score at each
visit:

```python
visits = efficacy.over_time(
    adqs,
    {"CHG": "Change from baseline"},
    time="AVISIT",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    labels={"BASE": "baseline score"},
).stats(["n", "mean (sd)"])
visits.compare(
    "Placebo", adjust=["BASE*AVISIT"], method=ts.mmrm(), groups=["High Dose"]
)
```

`covariance` is the covariance structure of the visits, and `df` the method for the degrees of
freedom. The defaults are `"unstructured"` and `"kenward-roger"`:

```python
visits.compare(
    "Placebo",
    adjust=["BASE*AVISIT"],
    method=ts.mmrm(covariance="toeplitz", df="satterthwaite"),
    groups=["High Dose"],
)
```

All values of `covariance`, with the difference at week 24:

```python
def week_24(**settings):
    table = visits.compare(
        "Placebo",
        adjust=["BASE*AVISIT"],
        method=ts.mmrm(**settings),
        groups=["High Dose"],
    )
    return table.frame.iloc[-1, -1]

shapes = ["unstructured", "toeplitz", "heterogeneous toeplitz"]
shapes += ["ar(1)", "heterogeneous ar(1)"]
shapes += ["compound symmetry", "heterogeneous compound symmetry"]
pd.DataFrame(
    {
        "covariance=": shapes,
        "High Dose minus Placebo": [week_24(covariance=name) for name in shapes],
    }
)
```

All values of `df`:

```python
ways = ["kenward-roger", "satterthwaite", "between-within"]
pd.DataFrame(
    {"df=": ways, "High Dose minus Placebo": [week_24(df=name) for name in ways]}
)
```

### Combined groups

A combined group from `pool` is compared too. Use its label:

```python
pooled = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", pool={"Any dose": ["Low Dose", "High Dose"]}
)
pooled.summary({"AGE": "Age (years)"}).stats("mean (sd)").compare(
    "Placebo", groups=["Any dose"]
)
```

### The treatment as the first column of `by=`

The groups are compared within each category of the other column:

```python
ts.subject_data(
    adsl,
    id="USUBJID",
    by=["TRT01A", "SEX"],
    levels={"TRT01A": ["Placebo", "High Dose"], "SEX": {"Women": "F", "Men": "M"}},
).summary({"AGE": "Age (years)"}).stats("mean (sd)").compare("Placebo")
```

### Errors

The reference must be one of your groups. The message lists them:

```{.python .error}
response.compare("Placebo")
```

The measure must match the table. A hazard ratio requires a table of
[`ts.survival`](survival.md):

```{.python .error}
response.compare("Chemotherapy", "hazard ratio (ci)")
```
