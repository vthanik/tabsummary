{{signature}}

## Names of the tests

| The table shows | Names |
|---|---|
| Numbers | [`"t test"`](#t-test-compare-two-means), [`"anova"`](#anova-compare-several-means), [`"wilcoxon"`](#wilcoxon-compare-two-groups-by-ranks), [`"kruskal-wallis"`](#kruskal-wallis-compare-several-groups-by-ranks) |
| Categories and events | [`"chi-square"`](#chi-square-compare-percents), [`"fisher"`](#fisher-compare-percents-with-small-counts), [`"trend"`](#trend-ordered-groups), [`"row means"`](#row-means-ordered-categories) |
| Time to an event | [`"log-rank"`](#log-rank-compare-survival-curves), [`"wilcoxon"`](#more-weight-for-early-events), [`"tarone-ware"`](#more-weight-for-early-events), [`"peto"`](#more-weight-for-early-events), [`"fleming-harrington"`](#fleming-harrington-choose-the-weights), [`"wald"`](#wald-the-test-of-the-hazard-ratio) |
| Rates | [`"exact"`](#exact-compare-two-rates) |

## See also

| | |
|---|---|
| [`Result.compare`](compare.md) | Compare the groups: differences and ratios |
| [`Result.precision`](precision.md) | Set the number of decimals |
| [Run a single test](../guide/compare.md#run-a-single-test) | `ts.stat`: a test that returns numbers |
| [Compare groups](../guide/compare.md) | User guide |

## Parameters

`tests`
:   Test to use.

    - Left out: the test that fits the cell. Means: t test, or analysis of variance for three or
      more groups. Medians alone: Wilcoxon, or Kruskal-Wallis. Percentages: chi-square. Times:
      log-rank. Rates: an exact test, which requires `.compare()`. The test for means runs on the
      logarithms if the comparison is `"mean ratio (ci)"`, or if the table shows a geometric mean and
      no mean or median.
    - `"fisher"`: one test for the whole table. [All names](#names-of-the-tests).
    - `{"AGE": "wilcoxon", "SEX": "fisher"}`: a dictionary with a test for each column. Other
      columns keep the default.
    - A function that receives a list with the values of each group and returns the p-value. It can
      also be a value of the dictionary. [Example](#your-own-test).

    Without `.compare()`, there is one overall p-value for all groups. After `.compare()`, there is
    one for each comparison, with the same groups, strata, model and options, such as
    `equal_variances=True`. What you pass here takes precedence.
    [Example](#the-test-that-matches-compare).

    A second `.p_values()` replaces the first.

`options`
:   Further options, passed by name.

    - `strata=["STAGE"]`: stratified test. Percentages: Cochran-Mantel-Haenszel. Ranks: van Elteren.
      Times: stratified log-rank. Means: linear model. [Example](#strata-a-stratified-test).
    - `adjust=["BASE"]`: covariates. The p-value is the one of the model.
      [Example](#adjust-the-test-of-a-model).
    - `correct_for`: correction for multiple tests. `"bonferroni"`, `"holm"`, `"hochberg"`,
      `"hommel"` and `"sidak"` control the family-wise error rate, `"fdr"` and `"by"` the false
      discovery rate. `"dunnett"` (all groups against one) and `"tukey"` (all pairs) are for means,
      including the adjusted means of a linear model (`adjust`, `strata`).
      [Example](#correct_for-and-family-adjust-for-multiple-testing).
    - `family`: p-values that are corrected together. `"groups"`: the comparisons of a row.
      `"rows"`: all rows of a comparison. `"all"`: all p-values of the table. Required with
      `correct_for`, except for `"dunnett"` and `"tukey"`.
    - `method`: variant of the test. For `"wilcoxon"`: `"normal"` (default), `"t"` or `"exact"`. For
      `"chi-square"`: `"pearson"` (default), `"corrected"` or `"likelihood ratio"`.
      [Example](#wilcoxon-compare-two-groups-by-ranks).
    - `correction=False`: Wilcoxon test without continuity correction.
    - `equal_variances=True`: t test with a pooled variance, for two groups. Default: separate
      variances (Welch). [Example](#t-test-compare-two-means).
    - `rho` and `gamma`: weights of `"fleming-harrington"`. At least one is required. The
      default of the other is 0. [Example](#fleming-harrington-choose-the-weights).

    For the number of decimals, use `.precision(p=".4f")`.

## Examples

The examples use two trials. `adsl` and `adae` come from a public CDISC study with three groups.
`cancer` is a simulated trial with two groups.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"},
)
cancer = ts.subject_data(
    pd.read_csv("data/cancer_adsl.csv"),
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"AGE": "Age (years)", "SEX": "Sex"},
)
```

### `tests`: the default test

By default, the test depends on the content of the cells, and a note names it. There is one
p-value for all groups together:

```python
table = safety.summary(["WEIGHTBL", "SEX"]).stats("mean (sd)")
table.p_values()
```

If the table shows only a median, a rank test is used:

```python
safety.summary("WEIGHTBL").stats("median (q1, q3)").p_values()
```

### After `.compare()`: one p-value for each comparison

```python
table.compare("Placebo").p_values()
```

### The test that matches `.compare()`

The test matches the confidence interval of the comparison. Here, both come from the classical t
test:

```python
age = cancer.summary("AGE").stats("mean (sd)")
age.compare("Chemotherapy", equal_variances=True).p_values()
```

If the method of the interval has its own test, this test is used:

```python
response = cancer.summary(flags={"Response": {"BOR": ["CR", "PR"]}})
response.compare("Chemotherapy", method="miettinen-nurminen").p_values()
```

A test that you name has precedence:

```python
response.compare("Chemotherapy", method="miettinen-nurminen").p_values("chi-square")
```

### `"t test"`: compare two means

```python
age.p_values("t test")
```

The groups may have different variances (Welch). For three or more groups, this is an analysis
of variance. `equal_variances=True` assumes equal variances:

```python
age.p_values("t test", equal_variances=True)
```

### `"anova"`: compare several means

The analysis of variance tests whether all means are equal:

```python
safety.summary("WEIGHTBL").stats("mean (sd)").p_values("anova")
```

### `"wilcoxon"`: compare two groups by ranks

The Wilcoxon rank-sum test, also called Mann-Whitney U test, compares the ranks of the values.
It is suitable for skewed data. For three or more groups, it becomes the Kruskal-Wallis test.

```python
age.p_values("wilcoxon")
```

`method="exact"` is for small groups:

```python
age.p_values("wilcoxon", method="exact")
```

`method="t"` uses the t distribution, and `correction=False` omits the continuity correction:

```python
age.p_values("wilcoxon", method="t")
```

```python
age.p_values("wilcoxon", correction=False)
```

### `"kruskal-wallis"`: compare several groups by ranks

```python
safety.summary("WEIGHTBL").stats("median (q1, q3)").p_values("kruskal-wallis")
```

### `"chi-square"`: compare percents

```python
sex = safety.summary("SEX")
sex.p_values("chi-square")
```

The test has two variants. `"corrected"` applies a continuity correction, for two groups and yes
or no only:

```python
sex.p_values("chi-square", method="likelihood ratio")
```

```python
response.p_values("chi-square", method="corrected")
```

### `"fisher"`: compare percents with small counts

Fisher's exact test is recommended if expected counts are below 5:

```python
events = safety.counts(adae, {"AEDECOD": "Adverse event"}, at_least="20%")
events.p_values("fisher")
```

### `"trend"`: ordered groups

The Cochran-Armitage test asks whether the percent increases or decreases with the dose. It uses
the order of the groups in the table:

```python
events.p_values("trend")
```

### `"row means"`: ordered categories

The stage of a disease is ordered: 1 is better than 4. This test compares the mean scores of the
groups, while `"chi-square"` ignores the order:

```python
liver = pd.read_csv("data/liver.csv")
stage = ts.summary(
    liver,
    {"stage": "Stage"},
    by="treatment",
    levels={"treatment": ["Placebo", "Drug"], "stage": [1, 2, 3, 4]},
)
stage.p_values("row means")
```

### `"log-rank"`: compare survival curves

The p-values are shown with five decimals to make the tests comparable:

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
survival = cancer.survival(
    adtte,
    time={"AVAL": "Survival (months)"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
).stats("median (ci)")
survival = survival.precision(p=".5f")
survival.p_values("log-rank")
```

### More weight for early events

The log-rank test gives all events the same weight. These three give more weight to early
events, the first one the most (Gehan-Breslow-Wilcoxon):

```python
survival.p_values("wilcoxon")
```

```python
survival.p_values("tarone-ware")
```

```python
survival.p_values("peto")
```

### `"fleming-harrington"`: choose the weights

A positive `rho` gives more weight to early events, a positive `gamma` to late ones. At least
one of them is required:

```python
survival.p_values("fleming-harrington", rho=1)
```

```python
survival.p_values("fleming-harrington", rho=0, gamma=1)
```

### `"wald"`: the test of the hazard ratio

The Wald test corresponds to the confidence interval of the hazard ratio, so it requires
`.compare()`:

```python
survival.compare("Chemotherapy").p_values("wald")
```

### `"exact"`: compare two rates

A rate is the number of events per 100 years of treatment. The test requires `.compare()`:

```python
rates = safety.counts(
    adae,
    flags={"Severe adverse events": {"AESEV": "SEVERE"}},
    time_at_risk="TRTDURD",
    time_unit="days",
).stats(categories="event rate")
rates.compare("Placebo").p_values("exact")
```

By default, the confidence interval of `.compare()` is not exact, and a note says so. With
`method="exact"`, both are:

```python
rates.compare("Placebo", method="exact").p_values()
```

### A dictionary: choose a test for each column

The other columns keep their default test. As in all examples, you can leave out the name
`tests`:

```python
table.p_values(tests={"WEIGHTBL": "wilcoxon", "SEX": "fisher"})
```

### Your own test

Pass a function that returns the p-value. It receives a list with the values of each group:

```python
from scipy import stats

def levene_test(groups):
    return stats.levene(*groups).pvalue

safety.summary("WEIGHTBL").stats("mean (sd)").p_values(levene_test)
```

### `strata=`: a stratified test

The groups are compared within each stratum. For percentages, this is the
Cochran-Mantel-Haenszel test:

```python
response.p_values(strata=["STAGE"])
```

For ranks, it is the van Elteren test, and for the time to an event the stratified log-rank
test:

```python
age.p_values("wilcoxon", strata=["STAGE"])
```

```python
survival.p_values(strata=["STAGE"])
```

After `.compare(..., strata=[...])`, the test uses the same strata:

```python
response.compare("Chemotherapy", "odds ratio (ci)", strata=["STAGE"]).p_values()
```

### `adjust=`: the test of a model

The model adjusts for other columns, for example the baseline score (analysis of covariance):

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
    labels={"BASE": "baseline score"},
).stats(["n", "mean (sd)"])
change.p_values(adjust=["BASE"])
```

After `.compare()`, the test uses the model of the comparison:

```python
change.compare("Placebo", adjust=["BASE"]).p_values()
```

### `correct_for=` and `family=`: adjust for multiple testing

If you run many tests, some p-values are small by chance. `correct_for` adjusts the p-values for
this, and `family` defines which tests belong together. For all comparisons within a row:

```python
compared = events.compare("Placebo").precision(p=".4f")
compared.p_values("fisher", correct_for="holm", family="groups")
```

For all rows of a comparison:

```python
compared.p_values("fisher", correct_for="holm", family="rows")
```

For all p-values of the table:

```python
compared.p_values("fisher", correct_for="holm", family="all")
```

Without `.compare()`, there is one p-value in each row, so the family is `"rows"`:

```python
events.p_values("fisher", correct_for="holm", family="rows")
```

`"fdr"` controls the false discovery rate by the method of Benjamini and Hochberg, and `"by"` by
the method of Benjamini and Yekutieli.

The other methods work in the same way. The table shows the adjusted p-values of the comparison
with the high dose:

```python
corrected = {}
for name in ["bonferroni", "holm", "hochberg", "hommel", "sidak", "fdr", "by"]:
    tests = compared.p_values("fisher", correct_for=name, family="all").tables["tests"]
    high = tests[tests["group"] == "High Dose"]
    corrected[name] = high.set_index("level")["p_corrected"]
pd.DataFrame(corrected).T.rename_axis("correct_for=").reset_index()
```

### `correct_for="dunnett"`: means against one group

```python
weight = safety.summary("WEIGHTBL").stats("mean (sd)")
weight.compare("Placebo").p_values(correct_for="dunnett")
```

After `.compare()` with `adjust` or `strata`, the Dunnett adjustment is applied to the comparisons of the
adjusted means:

```python
adjusted = change.compare("Placebo", adjust=["BASE"])
adjusted.p_values(correct_for="dunnett")
```

Adjusted means are correlated because they share the covariates. The p-value takes this correlation into
account exactly. PROC GLM and PROC MIXED use the Dunnett-Hsu approximation, so the last digits can
differ. With many groups and many covariates, the calculation would take too long. The function then
stops with an error that suggests `correct_for="holm"`.

`"dunnett"` and `"tukey"` require t tests or one linear model, and groups that share no subjects. For
rank tests, percentages, survival times, `ts.mmrm()` and pooled groups, use `correct_for="holm"`.

### `correct_for="tukey"`: means of all pairs

```python
weight.compare("all pairs").p_values(correct_for="tukey")
```

With `adjust`, the Tukey-Kramer method is applied to the adjusted means:

```python
change.compare("all pairs", adjust=["BASE"]).p_values(correct_for="tukey")
```

### Errors

The test must match the table. The message lists the possible ones:

```{.python .error}
sex.p_values("t test")
```

`correct_for` requires `family`:

```{.python .error}
compared.p_values("fisher", correct_for="holm")
```
