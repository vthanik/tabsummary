**The text in `.compare("Placebo")` is the name of one of your own groups.** It is not a word of
this package. Look at the headings of your table, take the group that you compare with, and write
its name as it stands there. In a trial with placebo that is often `"Placebo"`. In a cancer trial
it may be `"Chemotherapy"`, `"Standard"` or any other name that your data use:

| The groups in your data | You write | You get |
|---|---|---|
| Placebo, Low Dose, High Dose | `.compare("Placebo")` | Low Dose minus Placebo, High Dose minus Placebo |
| Chemotherapy, New drug | `.compare("Chemotherapy")` | New drug minus Chemotherapy |

{{signature}}

## See also

| | |
|---|---|
| [`Result.p_values`](p_values.md) | Add a p-value to each comparison |
| [`Result.subgroups`](subgroups.md) | The same comparison in men, women and so on |
| [`plot.forest`](plot/forest.md) | The comparisons as a figure |
| [Compare groups, and p-values](../guide/compare.md) | The guide to it |

## Parameters

`to`
:   The name of the group that all others are compared with, as it stands in the heading of your
    table.

    - The name of one of your groups: `.compare("Placebo")`. Large and small letters count.
    - `"all pairs"`: every group with every other. This is the only fixed word here.
    - Nothing: the first group of the table. Choose the order with `levels=` where you make the
      table.

    The result is always the other group minus this one, or divided by it. So minus 5 means: the
    other group is 5 lower.

`measure`
:   What is calculated from the two groups. `(ci)` behind it adds the interval. One text, or a list
    for several, each in its own column: `["difference (ci)", "risk ratio (ci)"]`.

    If the table shows percents:

    - `"difference (ci)"`: one percent minus the other, in percentage points. You get it if you
      write nothing.
    - `"risk ratio (ci)"`: one percent divided by the other. 2 means twice as many people.
    - `"odds ratio (ci)"`: the same with odds. It is farther from 1 than the risk ratio.
    - `"standardized difference"`: also for categories with several values.

    If the table shows numbers:

    - `"difference (ci)"`: of two means. The table must show `mean`.
    - `"median difference (ci)"`: Hodges-Lehmann. The table must show `median`.
    - `"mean ratio (ci)"`: of two geometric means. The table must show `geometric mean`.
    - `"standardized difference"`: the difference of the means in units of the SD.

    If you write nothing, each row gets the comparison that fits it. [Example with
    numbers](#measure-for-numbers).

    If the table shows the time to an event:

    - `"hazard ratio (ci)"`: below 1 means that the event comes later. You get it if you write
      nothing.
    - `"difference at 12 (ci)"`: the percent without the event at time 12, one minus the other.
    - `"mean time difference to 24 (ci)"` and `"mean time ratio to 24 (ci)"`: the mean time without
      the event, counted up to time 24. Use them if the hazard ratio changes over time.
      [Example](#measure-for-time-to-an-event).

    If the table shows rates: `"rate ratio (ci)"`, which you get if you write nothing, or
    `"rate difference (ci)"`. [Example](#measure-for-rates).

`groups`
:   Only these groups are compared: `groups=["High Dose"]`. The other groups stay in the table, but
    without a comparison. The names are those of the headings. A joined group of `pool=` works too.
    If you leave it out, every group is compared.

`place`
:   Where the comparison stands.

    - `"beside"`: in new columns at the right side. This is usual, and what you get for percents and
      numbers.
    - `"below"`: in new rows, below the group that it is about. The table stays narrow. You get it
      for time to an event if you write nothing.

    If `by=` names two columns, for example `by=["SEX", "TRT01A"]`, the groups are compared inside
    women and inside men. Beside, each comparison stands with its own part of the table.
    [Example](#two-columns-in-by).

`strata`
:   Columns that split the people into parts, for example `strata=["STAGE"]`. Patients are compared
    only with others of the same part, and the results of all parts give one number. Use the columns
    that were used when patients were put into the groups by chance (randomization). Your plan names
    them.

    What it does depends on the table:

    - Percents: the method of Mantel-Haenszel.
    - Time to an event: a Cox model with strata.
    - Means: a linear model with the columns in it.
    - Medians and rates cannot do it, and the call stops.

    One column can be a text, `strata="STAGE"`. Each value is one part, also of a number, so do not
    name a column with many values, such as the age. A column can stand in `strata=` or in
    `adjust=`, not in both.

`adjust`
:   Columns that a model holds equal: `adjust=["AGE", "STAGE"]`. The question is then: how do the
    groups differ between people of the same age and stage?

    - Means: a linear model (analysis of covariance). The table also shows an adjusted mean.
    - Percents: a logistic model, and the result is always an odds ratio.
    - Time to an event: a Cox model, and the result is a hazard ratio.
    - Medians and rates cannot do it.

    A column with texts is a category. A column with numbers counts as a number: each year of age
    adds the same. If the numbers are only names, such as the sites 701 and 702, use `strata=` or
    name them in `levels=`.

    `"BASE*AVISIT"` lets `BASE` count differently at each visit. It is for
    [`ts.mmrm()`](#methodtsmmrm-one-model-over-all-visits).

`method`
:   How the interval, and sometimes the number itself, is calculated. Each measure has its own
    methods. In every line the first one is what you get if you write nothing.

    - Difference of percents: `"newcombe"`, `"newcombe corrected"`, `"miettinen-nurminen"`,
      `"mee"`, `"wald"`, `"wald corrected"`, `"agresti-caffo"`, `"hauck-anderson"`, `"exact"`,
      `"exact plain"`.
    - The same with `strata=`: `"mantel-haenszel"`, `"miettinen-nurminen"`,
      `"miettinen-nurminen cmh weights"`, `"newcombe"`, `"minimum risk"`,
      `"minimum risk uncorrected"`, `"summary score"`.
    - Risk ratio: `"log"`, `"miettinen-nurminen"`, `"koopman"`. With `strata=` there is only one.
    - Odds ratio: `"log"`, `"exact"`, `"mid-p"`, `"miettinen-nurminen"`. With `strata=`:
      `"mantel-haenszel"`, `"exact"`.
    - Median difference: `"asymptotic"`, `"exact"`.
    - Rate ratio: `"log"`, `"exact"`, `"exact by likelihood"`, `"mid-p"`.
    - Rate difference: `"miettinen-nurminen"`, `"normal"`.

    Which one? The one that your plan names. If it names none, keep the first. The exact methods
    are for small counts, and give wider intervals. `"miettinen-nurminen"` is usual in trials that
    want to show that a drug is not worse.

    If you name a method that has a test of its own, such as `"wald"` or `"miettinen-nurminen"`,
    a `.p_values()` behind it takes this test, so that interval and p-value belong together. Name
    another test there if your plan wants it: `.p_values("chi-square")`.

    Two more forms:

    - A dictionary, `method={"odds ratio": "exact"}`: the measure stands left, its method right.
    - `method=ts.mmrm()`: one model over all visits, for a table of [`ts.over_time`](over_time.md).
      Its two words `covariance=` and `df=` are in
      [the example](#methodtsmmrm-one-model-over-all-visits).

`confidence`
:   How sure the intervals of this comparison are, as a number between 0 and 1: `confidence=0.90`
    gives 90% intervals. If you leave it out, it is the one of the table, and that is 0.95 if you
    did not change it. The intervals of the groups stay as they are.

`options`
:   More words, each for one kind of table. You write them like all others: `of="WEIGHTBL"`.

    - `of=`: compare only this column of the table, or a list of them.
      [Example](#of-only-one-column).
    - `equal_variances=True`: for a difference of means. It takes one common SD for both groups, as
      the classical t test. Without it, each group has its own (Welch). A `.p_values()` behind it
      takes the same. [Example](#equal_variances-the-classical-t-interval).
    - `not_worse_by=` with `higher_is_better=`: for a difference of percents. Is the group not worse
      than the other by this much? It changes the p-value of `.p_values()`, not the interval.
      [Example](#not_worse_by-and-equal_within-not-worse-or-equal).
    - `equal_within=`: for a difference of percents. Are both equal within these limits?
      `equal_within=(-0.1, 0.1)` is 10 percentage points to each side.
    - `ties=`: for the hazard ratio, what to do with two events at the same time. `"efron"` without
      the word, `"breslow"` as SAS does it, or `"exact"`.
      [Example](#ties-two-events-at-the-same-time).
    - `use=`: only with `adjust=` or `strata=`. `"all groups"` makes one model for all groups, and
      `"compared groups"` one for each pair. Without a model the call stops.
      [Example](#use-who-is-in-the-model).
    - `weights=`: only for adjusted means with a category in the model. `"equal"` counts each
      category the same, `"observed"` as often as it occurs. Without a model of means the call
      stops. [Example](#weights-how-the-categories-of-a-model-count).

## Examples

The data are from two trials. `adsl` and the tables behind it are a public CDISC study with the
groups Placebo, Low Dose and High Dose. `cancer` is a made-up trial with the groups Chemotherapy
and New drug.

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
)
cancer = ts.subject_data(
    pd.read_csv("data/cancer_adsl.csv"),
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)
```

### `to`: the name of your group

In the first trial the others are compared with the group `"Placebo"`:

```python
events = safety.counts(
    adae, flags={"Any adverse event": {}, "Severe": {"AESEV": "SEVERE"}}
)
events.compare("Placebo")
```

In the cancer trial no group is called Placebo. There the name is `"Chemotherapy"`:

```python
response = cancer.summary(flags={"Response": {"BOR": ["CR", "PR"]}})
response.compare("Chemotherapy")
```

The result is always the other group minus the one that you name. With the other name the sign turns
round:

```python
response.compare("New drug")
```

If you name nobody, it is the first group of the table:

```python
events.compare()
```

### `"all pairs"`: every group with every other

This is the only text here that is not a name of yours:

```python
events.compare("all pairs")
```

### `groups=`: only some comparisons

```python
events.compare("Placebo", groups=["High Dose"])
```

### `measure`: what is calculated

It is the second word in the brackets. Without it you get the difference and its 95% interval. The
interval (CI) holds the values that fit your data. For percents the difference is in percentage
points.

A risk ratio divides one percent by the other. 1 means equal:

```python
events.compare("Placebo", "risk ratio (ci)", groups=["High Dose"])
```

An odds ratio divides the odds. The odds are the people with the event divided by those without it:

```python
events.compare("Placebo", "odds ratio (ci)", groups=["High Dose"])
```

Without `(ci)` there is no interval:

```python
events.compare("Placebo", "difference")
```

A list gives several:

```python
events.compare("Placebo", ["difference (ci)", "risk ratio (ci)"], groups=["High Dose"])
```

### `measure` for numbers

A mean gets the difference of the means:

```python
safety.summary({"WEIGHTBL": "Weight (kg)"}).stats("mean (sd)").compare("Placebo")
```

A median gets the median difference (Hodges-Lehmann): the median of all differences between a
patient of one group and a patient of the other.

```python
safety.summary({"WEIGHTBL": "Weight (kg)"}).stats("median (q1, q3)").compare(
    "Placebo", "median difference (ci)"
)
```

A geometric mean gets a ratio. It is used for laboratory values and drug concentrations:

```python
adlb = pd.read_csv("data/adlb.csv")
alt = safety.summary(
    adlb, {"AVAL": "ALT (U/L)"}, where={"PARAMCD": "ALT", "AVISIT": "Week 24"}
)
alt.stats("geometric mean (geometric cv)").compare("Placebo", "mean ratio (ci)")
```

The standardized difference is the difference in units of the SD. Many journals want it in the first
table. More than 0.1 is often read as groups that are not alike.

```python
safety.summary({"AGE": "Age (years)", "SEX": "Sex"}).stats("mean (sd)").compare(
    "Placebo", "standardized difference"
)
```

### `measure` for time to an event

Without a word it is the hazard ratio. A hazard ratio below 1 means that the event comes later than
in the group that you name.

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

Three more words need a time. `difference at 12` compares the percents alive after 12 months. `mean
time difference to 24` and `mean time ratio to 24` compare the mean time alive in the first 24
months:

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

### `measure` for rates

A rate counts the events for 100 years of treatment. Two rates give a ratio or a difference:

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

### `place=`: beside or below

Without this word the comparison stands beside the groups:

```python
events.compare("Placebo", place="beside")
```

```python
events.compare("Placebo", place="below")
```

Time to an event stands below if you write nothing. `"beside"` moves it:

```python
survival.compare("Chemotherapy", place="beside")
```

### Two columns in `by=`

The groups of the second column are compared inside each value of the first, here the doses inside
women and inside men:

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

### `confidence=`: another interval

```python
events.compare("Placebo", confidence=0.90)
```

### `strata=`: compare inside each stratum

A stratum is a part of the patients, for example one stage of a disease. Patients are compared with
others of the same stage, and the results are put together:

```python
response.compare("Chemotherapy", "odds ratio (ci)", strata=["STAGE"])
```

```python
survival.compare("Chemotherapy", strata=["STAGE", "ECOG"])
```

### `adjust=`: hold other columns equal

The change of a memory score depends on the score at the start, `BASE`. A model compares the groups
as if all had started at the same score (analysis of covariance):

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

For yes or no the model gives an odds ratio, and for time to an event a hazard ratio:

```python
response.compare("Chemotherapy", adjust=["AGE", "STAGE"])
```

```python
survival.compare("Chemotherapy", adjust=["AGE", "STAGE"])
```

### Two comparisons in one table

Each `.compare()` adds its own columns:

```python
response.compare("Chemotherapy", "odds ratio (ci)").compare(
    "Chemotherapy", "odds ratio (ci)", adjust=["AGE", "STAGE"]
)
```

### `use=`: who is in the model

`"all groups"` is one model for all. You get it if you write nothing:

```python
change.compare("Placebo", adjust=["BASE"], use="all groups")
```

`"compared groups"` makes one model for each pair:

```python
change.compare("Placebo", adjust=["BASE"], use="compared groups")
```

### `weights=`: how the categories of a model count

`"equal"` gives every group of sites the same weight in the adjusted means. You get it if you write
nothing:

```python
change.compare("Placebo", adjust=["BASE", "SITEGR1"], weights="equal")
```

`"observed"` lets each one count as often as it occurs (the option OM of SAS):

```python
change.compare("Placebo", adjust=["BASE", "SITEGR1"], weights="observed")
```

### `of=`: only one column

```python
both = safety.summary({"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"}).stats(
    "mean (sd)"
)
both.compare("Placebo", of="WEIGHTBL", groups=["High Dose"])
```

### `equal_variances=`: the classical t interval

Without it the two groups may have different SDs (Welch). `True` takes one common SD for both:

```python
both.compare("Placebo", equal_variances=True, groups=["High Dose"])
```

A p-value behind it is the one of the classical t test:

```python
both.compare("Placebo", equal_variances=True, groups=["High Dose"]).p_values()
```

### `not_worse_by=` and `equal_within=`: not worse, or equal

Sometimes the new drug need not be better, only not worse by more than a limit. Your plan names the
limit. It is a share, so `0.1` stands for 10 percentage points. `higher_is_better=True` is for
something good, such as a response, and `False` for something bad, such as an adverse event:

```python
response.compare("Chemotherapy", not_worse_by=0.1, higher_is_better=True).p_values()
```

A small p-value says: not worse by this much. The test has one side, so compare the p-value with
0.025. That is the same as looking if the 95% interval stays above minus 10.

`equal_within=` asks if both groups are equal within two limits. Here the p-value is compared with
0.05, and the interval that belongs to it is the 90% interval:

```python
response.compare(
    "Chemotherapy", equal_within=(-0.1, 0.1), confidence=0.90
).p_values()
```

### `ties=`: two events at the same time

It is for the hazard ratio. Without it the method is `"efron"`. `"breslow"` is what SAS takes if you
write nothing there, and `"exact"` is its option `DISCRETE`:

```python
survival.compare("Chemotherapy", ties="efron").precision(ratio=".4f")
```

```python
survival.compare("Chemotherapy", ties="breslow").precision(ratio=".4f")
```

```python
survival.compare("Chemotherapy", ties="exact").precision(ratio=".4f")
```

### `method=`: the method of the interval

Your study plan may ask for another method. If you write nothing it is `"newcombe"` for a
difference, `"log"` for a ratio, and with `strata=` it is `"mantel-haenszel"`. One table with the
exact method:

```python
response.compare("Chemotherapy", method="exact")
```

These are all methods for the difference of two percents. `try_all` makes one table for each and
takes the last cell of its first row:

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

With `strata=` the difference has methods of its own:

```python
methods = ["mantel-haenszel", "miettinen-nurminen", "miettinen-nurminen cmh weights"]
methods += ["newcombe", "minimum risk", "minimum risk uncorrected", "summary score"]
try_all(methods, "difference (ci)", strata=["STAGE"])
```

And the odds ratio has two:

```python
try_all(["mantel-haenszel", "exact"], "odds ratio (ci)", strata=["STAGE"])
```

The median difference has `"asymptotic"`, which you get without the word, and `"exact"`. The second
is for small groups:

```python
site = ts.summary(
    adsl[adsl["USUBJID"].str.startswith("01-718")],
    {"WEIGHTBL": "Weight (kg)"},
    by="TRT01A",
    levels={"TRT01A": ["Placebo", "High Dose"]},
).stats("median (q1, q3)")
site.compare("Placebo", method="exact")
```

A rate ratio has four methods. Without the word it is `"log"`:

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

A rate difference has `"miettinen-nurminen"` (without the word) and `"normal"`:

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

### `method=ts.mmrm()`: one model over all visits

The model uses all visits of a patient together (mixed model for repeated measures, MMRM).
`BASE*AVISIT` means that the score at the start may count differently at each visit:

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

`covariance=` says how the visits of one patient go together, and `df=` how the degrees of freedom
are calculated. Without the words they are `"unstructured"` and `"kenward-roger"`:

```python
visits.compare(
    "Placebo",
    adjust=["BASE*AVISIT"],
    method=ts.mmrm(covariance="toeplitz", df="satterthwaite"),
    groups=["High Dose"],
)
```

All values of `covariance=`, with the difference at week 24:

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

And all values of `df=`:

```python
ways = ["kenward-roger", "satterthwaite", "between-within"]
pd.DataFrame(
    {"df=": ways, "High Dose minus Placebo": [week_24(df=name) for name in ways]}
)
```

### Joined groups

A joined group of `pool=` is compared too, by its name:

```python
pooled = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", pool={"Any dose": ["Low Dose", "High Dose"]}
)
pooled.summary({"AGE": "Age (years)"}).stats("mean (sd)").compare(
    "Placebo", groups=["Any dose"]
)
```

### Two columns in `by=`

The comparison stays inside each part of the other column:

```python
ts.subject_data(
    adsl,
    id="USUBJID",
    by=["TRT01A", "SEX"],
    levels={"TRT01A": ["Placebo", "High Dose"], "SEX": {"Women": "F", "Men": "M"}},
).summary({"AGE": "Age (years)"}).stats("mean (sd)").compare("Placebo")
```

### When something is wrong

The name of a group must be one of yours. The message shows them:

```{.python .error}
response.compare("Placebo")
```

A measure must fit the table. A hazard ratio needs a table of [`ts.survival`](survival.md):

```{.python .error}
response.compare("Chemotherapy", "hazard ratio (ci)")
```
