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
      no mean or median. The p-value of a `"median difference (ci)"` is always the Wilcoxon test. If
      the table compares means and medians, each has its own p-value.
      [Example](#means-and-medians-in-one-table).
    - The name of a test, for example `"fisher"`: one test for the whole table. [All
      names](#names-of-the-tests).
    - `"wilcoxon"`: also for a column of ordered categories, if `levels` gives their order.
      [Example](#wilcoxon-for-ordered-categories).
    - A dictionary with a test for each column, for example `{"AGE": "wilcoxon", "SEX": "fisher"}`.
      Other columns, and those with `None`, keep the default.
    - `False` in that dictionary: no p-value for this column, for example `{"AGE": False}`. It does not count
      in `correct_for` either. If every column has `False`, the table has no p-values.
      [Example](#no-p-value-for-one-column).
    - A function that receives the data of all groups and returns the p-value. It can also be a value of
      the dictionary. [Example](#your-own-test).

    Without `.compare()`, there is one overall p-value for all groups. After `.compare()`, there is
    one for each comparison, with the same groups, strata, model and options, such as
    `equal_variances=True`. What you pass here takes precedence. After `not_worse_by` or `equal_within`,
    leave out the name of the test: a named test ignores the margin.
    [Example](#the-test-that-matches-compare).

    A second `.p_values()` replaces the first.

`stars`
:   Stars behind small p-values, with a footnote that explains them. Default: `False`, no stars.

    - `True`: `*` for p < 0.05, `**` for p < 0.01, `***` for p < 0.001.
    - A list with your own limits, for example `[0.1, 0.05, 0.01]`. The p-value gets one star for each
      limit that it is below.

    The exact p-value decides, not the rounded one. With `correct_for`, the corrected p-value
    decides. [Example](#stars-mark-small-p-values).

`letters`
:   Letters behind the mean of each group. Groups in a row that share a letter do not differ
    significantly at the 5% level. The largest mean has the letter `a`. Default: no letters.

    - `"tukey"`: Tukey test of all pairs. For groups of different size, it is the Tukey-Kramer test.
    - `"holm"`, `"bonferroni"`, `"hochberg"`, `"hommel"`, `"sidak"`, `"fdr"`, `"by"`: t tests of all
      pairs with a common variance, corrected by this method.

    Other rows of the table, such as percentages and medians, stay without letters. Not available
    with `adjust`, `strata` or weights. [Example](#letters-which-means-differ).

`statistic`
:   `True` shows the test statistic beside each p-value, in a column `Statistic`. It is t, z, F or
    chi-square, depending on the test. A test without a statistic, such as `"fisher"`, leaves the cell
    empty. The degrees of freedom are in `.tables["tests"]`. Default: `False`.
    [Example](#statistic-show-the-test-statistic).

`mark_tests`
:   `True` puts a small letter behind each p-value, and a footnote for each letter names the test. If the whole
    table has the same test, there are no letters. Default: `False`: a footnote names the test and its rows.
    [Example](#mark_tests-which-test-belongs-to-which-p-value).

`place`
:   Position of the p-values.

    - `"beside"`: in a column at the right. This is the default, unless `.compare(place="below")` puts
      the comparison below.
    - `"below"`: in a row of their own, below the rows of the column. Without `.compare()`, the
      p-value stands in the column of the last group. [Example](#place-a-row-for-the-p-value).

`options`
:   Further options, passed by name. A name that is not in this list raises an error.

    - `strata`: columns for a stratified test, for example `strata=["STAGE"]`. Percentages:
      Cochran-Mantel-Haenszel. Ranks: van Elteren. Times: stratified log-rank. Means: linear model.
      [Example](#strata-a-stratified-test).
    - `adjust`: columns with covariates, for example `adjust=["BASE"]`, the baseline score. The
      p-value is the one of the model. [Example](#adjust-the-test-of-a-model).
    - `correct_for`: correction for multiple tests. `"bonferroni"`, `"holm"`, `"hochberg"`,
      `"hommel"` and `"sidak"` control the family-wise error rate, `"fdr"` and `"by"` the false
      discovery rate. `"dunnett"` (all groups against one) and `"tukey"` (all pairs) are for means,
      including the adjusted means of a linear model (`adjust`, `strata`).
      [Example](#correct_for-and-family-adjust-for-multiple-testing).
    - `family`: p-values that are corrected together. `"groups"`: the comparisons of a row.
      `"rows"`: all rows of a comparison. `"all"`: all p-values of the table. Required with
      `correct_for`, except for `"dunnett"` and `"tukey"`.
    - `method`: variant of the test. For `"wilcoxon"`: `"normal"` (default), `"t"` or `"exact"`. For
      `"chi-square"`: `"pearson"` (default), `"corrected"` or `"likelihood ratio"`. `"exact"` and
      `"corrected"` need two groups. Other tests of the table do not change.
      [Example](#wilcoxon-compare-two-groups-by-ranks).
    - `scores`: a number for each group, for `"trend"`, for example the doses `[0, 54, 81]`. Default: 1,
      2, 3. [Example](#trend-ordered-groups).
    - `test`: test of the Cox model, for `"wald"`: `"wald"` (default), `"score"` or
      `"likelihood ratio"`. [Example](#wald-the-test-of-the-hazard-ratio).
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
import tabsummary as ts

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

A table with a mean and a median has one p-value, the one of the means. A table without either, for
example with `min, max` only, also gets the test of the means. If the table shows a median and no mean, a
rank test is used:

```python
safety.summary("WEIGHTBL").stats("median (q1, q3)").p_values()
```

### After `.compare()`: one p-value for each comparison

```python
table.compare("Placebo").p_values()
```

### The test that matches `.compare()`

After `.compare()`, the measure and its `method` choose the test:

| Measure | `method` | Test |
|---|---|---|
| Difference of means | | t test, with the variances of the interval |
| Median difference | | Wilcoxon |
| Difference of percentages | `"newcombe"` (default), `"newcombe corrected"`, `"agresti-caffo"`, `"exact"`, `"exact plain"` | Chi-square |
| | `"miettinen-nurminen"`, `"mee"`, `"wald"`, `"wald corrected"`, `"hauck-anderson"` | The test of the same method |
| Risk ratio | `"log"` (default) | Wald test of the logarithm |
| | `"miettinen-nurminen"`, `"koopman"` | Score test |
| Odds ratio | `"log"` (default) | Wald test of the logarithm |
| | `"exact"`, `"mid-p"` | Fisher, Fisher with mid-p |
| Hazard ratio, difference at a time, restricted mean | | Log-rank |

If the test does not belong to the interval, one can be significant and the other not. For the same method
in both, choose a `method` with its own test, or name the test: `"fisher"` for an exact p-value,
`"wald"` for a hazard ratio.

Here, interval and p-value both come from the classical t test:

```python
age = cancer.summary("AGE").stats("mean (sd)")
age.compare("Chemotherapy", equal_variances=True).p_values()
```

Here, both come from the method of Miettinen and Nurminen:

```python
response = cancer.summary(flags={"Response": {"BOR": ["CR", "PR"]}})
response.compare("Chemotherapy", method="miettinen-nurminen").p_values()
```

### Means and medians in one table

If a table compares the means and the medians, there are two p-values. The one beside the difference of
the means is from the t test, the one beside the median difference from the Wilcoxon test. The notes name
both:

```python
two = cancer.summary("AGE").stats(["n", "mean (sd)", "median"])
two.compare("Chemotherapy").p_values()
```

### A test that you name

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

The analysis of variance tests whether all means are equal. With two groups, it is the classical t test:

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

### `"wilcoxon"` for ordered categories

The stage of a disease is ordered: 1 is better than 4. If `levels` gives the order, the test compares the
ranks of the categories:

```python
liver = pd.read_csv("data/liver.csv")
stage = ts.summary(
    liver,
    {"stage": "Stage"},
    by="treatment",
    levels={"treatment": ["Placebo", "Drug"], "stage": [1, 2, 3, 4]},
)
stage.p_values("wilcoxon")
```

`"chi-square"` ignores the order, and [`"row means"`](#row-means-ordered-categories) uses the numbers
1, 2, 3 and 4 as scores. If the table also has numeric columns, name the column of the categories in a
dictionary, for example `{"stage": "wilcoxon"}`.

### `"kruskal-wallis"`: compare several groups by ranks

With two groups, this is the Wilcoxon test with its continuity correction. For the p-value of the
Kruskal-Wallis test in SAS and R, use `.p_values("wilcoxon", correction=False)`.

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

By default, the steps between the groups are equal. `scores` sets other distances, here the doses in mg.
A note names them:

```python
severe = safety.counts(adae, flags={"Severe adverse event": {"AESEV": "SEVERE"}})
severe.p_values("trend", scores=[0, 54, 81])
```

### `"row means"`: ordered categories

This test compares the mean scores of the groups, while `"chi-square"` ignores the order:

```python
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

`test` chooses another test of the same Cox model. `"score"` is close to the log-rank test:

```python
survival.compare("Chemotherapy").p_values("wald", test="likelihood ratio")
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

Pass a function that returns the p-value as one number. It has one parameter, a list with the values of
each group, without missing values. After `.compare()`, it is called for each comparison, with the
values of the group and then those of the reference:

```python
from scipy import stats

def levene_test(groups):
    return stats.levene(*groups).pvalue

safety.summary("WEIGHTBL").stats("mean (sd)").p_values(levene_test)
```

The note shows the name of the function, here `levene test`. To change it, use
`.texts({"levene test": "Levene test"})`. If the function returns `nan`, the cell shows `NE`. A function
of `scipy` cannot be passed directly, because it has one parameter for each group.

For a category, the function receives an array of counts: a line for each group, a column for each
category. This is the chi-square test with the continuity correction:

```python
def corrected(counts):
    return stats.chi2_contingency(counts, correction=True).pvalue

two = {"TRT01A": ["Placebo", "High Dose"]}
safety.summary("SEX", levels=two).p_values(corrected)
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

### No p-value for one column

The analysis plan does not always ask for a test in each row. `False` leaves one out:

```python
safety.summary(["AGE", "SEX", "WEIGHTBL"]).p_values({"SEX": False})
```

### `statistic=`: show the test statistic

```python
table.p_values(statistic=True)
```

After `.compare()`, there is one for each comparison. The sign is the one of the difference:

```python
age.compare("Chemotherapy").p_values(statistic=True)
```

The degrees of freedom are in `.tables`:

```python
table.p_values(statistic=True).tables["tests"][
    ["column", "method", "statistic", "df", "df2", "p_value"]
]
```

`.precision(statistic=".3f")` sets the decimals.

### `mark_tests=`: which test belongs to which p-value

If the table has several tests, the footnotes name the rows of each test:

```python
safety.summary(["AGE", "SEX", "WEIGHTBL"]).p_values({"SEX": "fisher", "WEIGHTBL": "kruskal-wallis"})
```

Journals often want a small letter at each p-value instead:

```python
safety.summary(["AGE", "SEX", "WEIGHTBL"]).p_values(
    {"SEX": "fisher", "WEIGHTBL": "kruskal-wallis"}, mark_tests=True
)
```

If the table also has stars or the letters of `letters`, the marks are numbers or symbols, so that nobody mixes them up.
If the whole table has one test, there is nothing to tell apart, and it has no marks.

### `place=`: a row for the p-value

```python
age.p_values(place="below", statistic=True)
```

For three or more groups, the label says that the p-value belongs to all of them:

```python
change.p_values(place="below")
```

### `stars=`: mark small p-values

```python
table.p_values(stars=True)
```

With your own limits:

```python
table.p_values(stars=[0.1, 0.05, 0.01])
```

To put the stars behind the difference, write `{stars}` in the cell of `.compare()`. They belong to
the p-value that `.p_values()` would show:

```python
weight.compare("Placebo", "difference (ci){stars}")
```

### `letters=`: which means differ

The analysis of variance tests whether all means are equal. The letters show which groups differ:

```python
chicks = pd.read_csv("data/chicks.csv")
grown = ts.summary(
    chicks, {"weight": "Weight on day 21 (g)"}, by="diet", where={"day": 21}
).stats("mean (sd)")
lettered = grown.p_values("anova", letters="tukey")
lettered
```

Diet 1 and diet 3 share no letter, so they differ. Diet 2 has both letters, so it differs from neither
of them. This does not mean that the diets are equal: the data may be too few to show a difference.

The p-values of all pairs are in `.tables`:

```python
lettered.tables["letters"][["group", "reference", "p_value"]]
```

`letters="holm"` uses t tests with the Holm correction instead of the Tukey test:

```python
grown.p_values("anova", letters="holm")
```

In a PDF, Word, RTF or HTML file, the letters are raised. The footnote marks of `tabreport` are then
symbols, or numbers if the table also has stars, so that they cannot be mistaken for the letters.

### Errors

The test must match the table. The message lists the possible ones:

```{.python .error}
sex.p_values("t test")
```

`"wilcoxon"` is for numbers and for categories with an order in `levels`. For a yes or no row, use
`"chi-square"` or `"fisher"`. Letters require means.

`mark_tests` does not name a test. The test is the first parameter:

```{.python .error}
sex.p_values(mark_tests="fisher")
```

`correct_for` requires `family`:

```{.python .error}
compared.p_values("fisher", correct_for="holm")
```
