A p-value says how often chance alone would give a difference at least as large as the one in your
data. A small p-value means: chance alone is not a good explanation. It does not say how large the
difference is. For that use [`.compare()`](compare.md).

{{signature}}

## Names of the tests

| The table shows | Names |
|---|---|
| Numbers | [`"t test"`](#t-test-two-means), [`"anova"`](#anova-the-means-of-several-groups), [`"wilcoxon"`](#wilcoxon-ranks-of-two-groups), [`"kruskal-wallis"`](#kruskal-wallis-ranks-of-several-groups) |
| Categories and events | [`"chi-square"`](#chi-square-percents), [`"fisher"`](#fisher-percents-with-small-counts), [`"trend"`](#trend-groups-with-an-order), [`"row means"`](#row-means-answers-with-an-order) |
| Time to an event | [`"log-rank"`](#log-rank-two-survival-curves), [`"wilcoxon"`](#more-weight-for-early-events), [`"tarone-ware"`](#more-weight-for-early-events), [`"peto"`](#more-weight-for-early-events), [`"fleming-harrington"`](#fleming-harrington-your-own-weights), [`"wald"`](#wald-the-test-of-the-hazard-ratio) |
| Rates | [`"exact"`](#exact-two-rates) |

## See also

| | |
|---|---|
| [`Result.compare`](compare.md) | How large the difference is |
| [`Result.precision`](precision.md) | The decimals of a p-value: `p=".4f"` |
| [One test without a table](../guide/compare.md#one-test-alone-without-a-table) | `ts.stat` |
| [Compare groups, and p-values](../guide/compare.md) | The guide to it |

## Parameters

`tests`
:   Which test is used.

    - Nothing: the test that fits the cell. A mean gets the t test, or the analysis of variance if
      there are three groups or more. A median alone gets the Wilcoxon test, or Kruskal-Wallis.
      Percents get the chi-square test, times the log-rank test, and rates an exact test,
      which needs `.compare()` first.
    - One name, `.p_values("fisher")`: this test for the whole table. It must fit something in it.
      [All names](#names-of-the-tests).
    - A dictionary, `.p_values({"AGE": "wilcoxon", "SEX": "fisher"})`: your column stands left, the
      test right. The other columns keep the test that fits.
    - A function of your own. It gets a list with the values of each group and gives back the
      p-value. It can stand in a dictionary too. [Example](#your-own-test).

    Without `.compare()` there is one p-value for all groups together. After `.compare()` there is
    one for each comparison, and it follows the comparison: same groups, same strata, same model.
    It also follows the words that you wrote there, such as `equal_variances=True`, `not_worse_by=`
    or a `method=` that has a test of its own. What you write here wins.
    [Example](#it-follows-the-words-of-compare).

    If you write this step twice, the second one replaces the first.

    Choose the test before you see the data. If you try several and take the smallest p-value, it no
    longer means what it says.

`options`
:   More words. You write them like all others: `strata=["STAGE"]`.

    - `strata=`: columns that split the people into parts. The test compares people of the same
      part. It becomes the Cochran-Mantel-Haenszel test for percents, van Elteren for ranks, a
      stratified log-rank test for times, and a linear model for means.
      [Example](#strata-test-inside-each-stratum).
    - `adjust=`: columns that a model holds equal, for example the value at the start. The p-value
      is the one of the model. [Example](#adjust-the-test-of-a-model).
    - `correct_for=`: makes the p-values larger, because with many tests one is small by chance.
      `"bonferroni"`, `"holm"`, `"hochberg"`, `"hommel"` and `"sidak"` keep the risk of even one
      wrong finding low. `"holm"` is never worse than `"bonferroni"`. `"fdr"` and `"by"` allow some
      wrong findings, but only a small part of all findings. `"dunnett"` (all groups against one)
      and `"tukey"` (all pairs) are for means. [Example](#correct_for-and-family-many-tests).
    - `family=`: which p-values belong together. You must write it with `correct_for=`, but not with
      `"dunnett"` and `"tukey"`. `"groups"`: the comparisons in one row. `"rows"`: all rows of one
      comparison. `"all"`: all p-values of the table.
    - `method=`: another form of the test. For `"wilcoxon"` it is `"normal"` (without the word),
      `"t"` or `"exact"`. For `"chi-square"` it is `"pearson"` (without the word), `"corrected"` or
      `"likelihood ratio"`. [Example](#wilcoxon-ranks-of-two-groups).
    - `correction=False`: the Wilcoxon test without its continuity correction.
    - `equal_variances=True`: the classical t test with one common SD. It is for two groups. Without
      it, each group has its own SD (Welch). [Example](#t-test-two-means).
    - `rho=` and `gamma=`: the weights of `"fleming-harrington"`. It needs at least one of them. The
      other one is 0. [Example](#fleming-harrington-your-own-weights).

    The number of decimals is not here. Write `.precision(p=".4f")`.

## Examples

The data are from two trials. `adsl` and `adae` are a public CDISC study with three groups. `cancer`
is a made-up trial with two groups.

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

### `tests`: without it, the package chooses

The package takes the test that fits the cell, and a note names it. There is one p-value for all
groups together:

```python
table = safety.summary(["WEIGHTBL", "SEX"]).stats("mean (sd)")
table.p_values()
```

If the table shows only a median, the test uses ranks and not means:

```python
safety.summary("WEIGHTBL").stats("median (q1, q3)").p_values()
```

### After `.compare()`: one p-value for each comparison

```python
table.compare("Placebo").p_values()
```

### It follows the words of `.compare()`

Here the interval is the one of the classical t test, and so is the p-value:

```python
age = cancer.summary("AGE").stats("mean (sd)")
age.compare("Chemotherapy", equal_variances=True).p_values()
```

A method of the interval that has its own test gives this test:

```python
response = cancer.summary(flags={"Response": {"BOR": ["CR", "PR"]}})
response.compare("Chemotherapy", method="miettinen-nurminen").p_values()
```

A test that you name here wins:

```python
response.compare("Chemotherapy", method="miettinen-nurminen").p_values("chi-square")
```

### `"t test"`: two means

```python
age.p_values("t test")
```

The groups may have different SDs (Welch). With three groups or more this name gives the analysis of
variance. `equal_variances=True` takes one common SD:

```python
age.p_values("t test", equal_variances=True)
```

### `"anova"`: the means of several groups

Analysis of variance asks: are all means equal?

```python
safety.summary("WEIGHTBL").stats("mean (sd)").p_values("anova")
```

### `"wilcoxon"`: ranks of two groups

The values are put in order, and the test compares their places. Use it for values with a long tail.
It is also called Mann-Whitney U test. With three groups or more this name gives the Kruskal-Wallis
test.

```python
age.p_values("wilcoxon")
```

`method="exact"` is for small groups:

```python
age.p_values("wilcoxon", method="exact")
```

`method="t"` reads the p-value from the t distribution, and `correction=False` leaves out the
continuity correction:

```python
age.p_values("wilcoxon", method="t")
```

```python
age.p_values("wilcoxon", correction=False)
```

### `"kruskal-wallis"`: ranks of several groups

```python
safety.summary("WEIGHTBL").stats("median (q1, q3)").p_values("kruskal-wallis")
```

### `"chi-square"`: percents

```python
sex = safety.summary("SEX")
sex.p_values("chi-square")
```

Two more forms of it. `"corrected"` has a continuity correction and is only for two groups and yes
or no:

```python
sex.p_values("chi-square", method="likelihood ratio")
```

```python
response.p_values("chi-square", method="corrected")
```

### `"fisher"`: percents with small counts

Fisher's exact test counts all possible tables. Use it when some counts are below 5:

```python
events = safety.counts(adae, {"AEDECOD": "Adverse event"}, at_least="20%")
events.p_values("fisher")
```

### `"trend"`: groups with an order

Does the percent rise with the dose? The test (Cochran-Armitage) takes the groups in the order of
the table:

```python
events.p_values("trend")
```

### `"row means"`: answers with an order

The stage of a disease has an order: 1 is better than 4. This test compares the mean stage of the
groups, and `"chi-square"` would not use the order:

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

### `"log-rank"`: two survival curves

The p-values have five decimals here, so that you can compare the tests:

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

The log-rank test counts every event in the same way. These three give early events more weight, the
first one most (Gehan-Breslow-Wilcoxon):

```python
survival.p_values("wilcoxon")
```

```python
survival.p_values("tarone-ware")
```

```python
survival.p_values("peto")
```

### `"fleming-harrington"`: your own weights

`rho=` above 0 gives early events more weight, and `gamma=` late events. Write at least one of them:

```python
survival.p_values("fleming-harrington", rho=1)
```

```python
survival.p_values("fleming-harrington", rho=0, gamma=1)
```

### `"wald"`: the test of the hazard ratio

It belongs to the interval of the hazard ratio, so it needs `.compare()` first:

```python
survival.compare("Chemotherapy").p_values("wald")
```

### `"exact"`: two rates

A rate counts the events for 100 years of treatment. The test needs `.compare()` first:

```python
rates = safety.counts(
    adae,
    flags={"Severe adverse events": {"AESEV": "SEVERE"}},
    time_at_risk="TRTDURD",
    time_unit="days",
).stats(categories="event rate")
rates.compare("Placebo").p_values("exact")
```

The interval of `.compare()` is not exact if you write nothing there, and a note says so. With
`method="exact"` both are:

```python
rates.compare("Placebo", method="exact").p_values()
```

### A dictionary: a test for each column

The other columns keep their usual test. You can leave out `tests=`, as in all other examples:

```python
table.p_values(tests={"WEIGHTBL": "wilcoxon", "SEX": "fisher"})
```

### Your own test

Give a function that returns the p-value. It gets a list with the values of each group:

```python
from scipy import stats


def levene_test(groups):
    return stats.levene(*groups).pvalue


safety.summary("WEIGHTBL").stats("mean (sd)").p_values(levene_test)
```

### `strata=`: test inside each stratum

Patients are compared with others of the same stage. For percents this is the
Cochran-Mantel-Haenszel test:

```python
response.p_values(strata=["STAGE"])
```

For ranks it is the van Elteren test, and for time to an event the stratified log-rank test:

```python
age.p_values("wilcoxon", strata=["STAGE"])
```

```python
survival.p_values(strata=["STAGE"])
```

After `.compare(..., strata=[...])` the test takes the strata by itself:

```python
response.compare("Chemotherapy", "odds ratio (ci)", strata=["STAGE"]).p_values()
```

### `adjust=`: the test of a model

The model holds the other columns equal, for example the score at the start (analysis of
covariance):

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

After `.compare()` it takes the model of the comparison:

```python
change.compare("Placebo", adjust=["BASE"]).p_values()
```

### `correct_for=` and `family=`: many tests

With many tests one of them is small by chance. `correct_for=` makes the p-values larger to allow
for that, and `family=` says which of them belong together. Each comparison in one line:

```python
compared = events.compare("Placebo").precision(p=".4f")
compared.p_values("fisher", correct_for="holm", family="groups")
```

All lines of one comparison:

```python
compared.p_values("fisher", correct_for="holm", family="rows")
```

All p-values of the table:

```python
compared.p_values("fisher", correct_for="holm", family="all")
```

Without `.compare()` there is one p-value in each line, so the family is `"rows"`:

```python
events.p_values("fisher", correct_for="holm", family="rows")
```

`"fdr"` is the false discovery rate of Benjamini and Hochberg, and `"by"` the one of Benjamini and
Yekutieli.

These methods work in the same way. The table shows the corrected p-values of the comparison with
the high dose:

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

### `correct_for="tukey"`: means of all pairs

```python
weight.compare("all pairs").p_values(correct_for="tukey")
```

### When something is wrong

A test must fit the table. The message shows what fits:

```{.python .error}
sex.p_values("t test")
```

`correct_for=` needs `family=`, because the package cannot know which tests belong together:

```{.python .error}
compared.p_values("fisher", correct_for="holm")
```
