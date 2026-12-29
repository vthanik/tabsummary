# Compare groups, and p-values

Two steps compare. `.compare()` says **how large** a difference is, with an interval.
`.p_values()` says **how surprising** it would be if there were no difference.

| Word | What it means |
|---|---|
| Difference | One group minus the other |
| Ratio | One group divided by the other. 1 means equal |
| 95% interval (CI) | Values that fit the data. If 0 is inside the interval of a difference, the data also fit "no difference" |
| p-value | How often chance alone would give a difference at least this large |

```python
import pandas as pd
import tabular_summary as ts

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

## Show how large the difference is

Name the group that you compare with:

```python
overview.compare("Placebo")
```

**It is always the other group minus the one that you name.** 11.9 means that the low dose has
11.9 percentage points more than placebo. If you name nobody, it is the first group.

For a ratio, say which:

```python
overview.compare("Placebo", "risk ratio (ci)")
```

| You write | You get |
|---|---|
| nothing | The difference, with its interval |
| `"risk ratio (ci)"` | One percent divided by the other |
| `"odds ratio (ci)"` | One odds divided by the other |
| `"mean ratio (ci)"` | The ratio of two geometric means, for drug concentrations |
| `"standardized difference"` | The difference in units of the SD, without a p-value. Many journals want it in the first table. More than 0.1 is often read as groups that are not alike |
| `"hazard ratio (ci)"` | For [time to event](survival.md) |
| `["difference (ci)", "risk ratio (ci)"]` | Both |

`place="below"` puts the comparison under each line and not beside it:

```python
overview.compare("Placebo", ["difference (ci)", "risk ratio (ci)"], place="below")
```

`groups=["High Dose"]` compares only this one. `confidence=0.90` gives 90% intervals.

## Add p-values

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)").p_values()
```

You did not name a test, so the package takes the one that fits the cell:

| The cell shows | Two groups | Three groups or more |
|---|---|---|
| A mean | t test for unequal variances (Welch) | Analysis of variance |
| A geometric mean without a mean, or a `mean ratio` | The same t test, of the logarithms | Analysis of variance of the logarithms |
| Only a median | Wilcoxon rank sum test | Kruskal-Wallis test |
| A percent | Chi-square test | Chi-square test |
| Time to event | Log-rank test | Log-rank test |

These are the defaults of SAS, and the note below the table names the test that was used. The
package never looks at your data to pick a test, for example "normal or not". A choice made
after a look at the data makes p-values too small.

## Choose the test

One test for all, or one for each column:

```python
safety.summary(["AGE", "WEIGHTBL", "SEX"]).stats("mean (sd)").p_values(
    {"WEIGHTBL": "wilcoxon", "SEX": "fisher"}
)
```

| Name | Use it when |
|---|---|
| `"t test"` | You compare two means |
| `"anova"` | You compare the means of three groups or more |
| `"wilcoxon"`, `"kruskal-wallis"` | The values have a long tail, or are only an order |
| `"chi-square"` | You compare percents and the groups are large |
| `"fisher"` | You compare percents and some counts are below 5 |
| `"trend"` | The groups have an order, such as a dose, and the outcome is yes or no |

If counts are too small for the chi-square test, a note says so.

## Both together

After `.compare()`, each comparison gets its own p-value:

```python
overview.compare("Placebo").p_values("fisher")
```

## Allow for other things

Two groups can differ in more than the treatment. `strata=` compares inside each stratum, for example
each hospital, and puts the results together:

```python
overview.compare("Placebo", "risk ratio (ci)", strata=["AGEGR1"]).p_values()
```

`adjust=` puts columns into a model, such as the baseline value. The result of a trial takes the
efficacy population and the planned treatment:

```python
adqs = pd.read_csv("data/adqs.csv")  # a memory score, lower is better
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"EFFFL": "Y"})
efficacy.over_time(
    adqs, {"CHG": "Change from baseline"}, time="AVISIT",
    levels={"AVISIT": ["Week 24"]},
).stats("mean (sd)").compare("Placebo", adjust=["BASE"]).p_values()
```

## Look at parts of the people

`.subgroups()` repeats one comparison in every part:

```python
itching = safety.counts(
    adae, {"AEDECOD": "Term"}, where={"TRTEMFL": "Y", "AEDECOD": "Pruritus"}
)
itching.compare("Placebo", groups=["High Dose"]).subgroups(
    ["SEX", "AGEGR1"], interaction=True
)
```

The p-value for interaction asks if the effect differs between the lines. A single line with a small
p-value proves nothing, because many lines give one by chance.

Name columns that describe the people, such as sex or age group. With the column of the groups itself
nothing is left to compare, so the call stops:

```{.python .error}
itching.compare("Placebo", groups=["High Dose"]).subgroups("TRT01A")
```

## Correct for many tests

```python
overview.compare("Placebo").p_values("fisher", correct_for="holm", family="all")
```

`family=` says which tests belong together: `"groups"` in one line, `"rows"` in one column, or
`"all"`. `"dunnett"` and `"tukey"` are for means.

## One test alone, without a table

Every statistic is also a function in `ts.stat`. Give it numbers and you get the answer with all
its parts:

```python
high = adsl.query("TRT01A == 'High Dose'")["WEIGHTBL"]
placebo = adsl.query("TRT01A == 'Placebo'")["WEIGHTBL"]
ts.stat.t_test(high, placebo)
```

If you know the name in SAS or R, look here: [How SAS and R names map](names.md).

## The methods behind the numbers

| Number | Method | Another one |
|---|---|---|
| Interval of a percent | Wilson | `.stats(percent_ci="exact")` for Clopper-Pearson, and others |
| Difference of percents | Newcombe | `.compare("Placebo", method="wald")` |
| Risk ratio, odds ratio | On the log scale | `.compare("Placebo", "odds ratio (ci)", method="exact")` |
| Difference of means | t, unequal variances | `.compare("Placebo", equal_variances=True)` |
| Percentiles | SAS rule 5 | none |

Two differences to R that people meet: R corrects the chi-square test of a 2 by 2 table
(`correct = TRUE`), and SAS and this package do not. R counts quartiles in another way, so they
can differ in small groups.
