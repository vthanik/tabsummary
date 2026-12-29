# How large is the difference?

A point is the effect, and its line is the 95% interval. If the line crosses "no difference", the
data also fit no difference.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)
```

## Forest plots

One line for each group of patients:

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
overall = patients.survival(
    adtte, time={"AVAL": "Survival"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
# New drug against Chemotherapy
effect = overall.compare("Chemotherapy", "hazard ratio (ci)")
effect.subgroups(["SEX", "STAGE", "ECOG"]).plot(
    favors=("New drug", "Chemotherapy")
)
```

A model draws the same kind of figure:

```python
births = pd.read_csv("data/births.csv")
ts.model(
    births,
    kind="logistic",
    event={"low_weight": "yes"},
    predictors={"age": "Age (years)", "smokes": "Smokes", "race": "Race"},
    reference={"smokes": "no", "race": "White"},
    per={"age": 5},
).plot()
```

You can also give finished numbers to `ts.plot.forest`: the columns with the name, the estimate
and its two limits.

## Adverse events against placebo

Left: the percent of patients in each group. Right: the difference. The largest stands on top:

```python
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)

safety.plot.dots(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    levels={"TRT01A": ["Placebo", "High Dose"]},
    compare="Placebo",
    at_least="8%",
    labels={"AEDECOD": "Adverse event"},
)
```

`measure="risk ratio"` divides the percents and does not subtract them. `heading="AEBODSYS"` puts the
terms below their class.

## All adverse events at once

Each point is an adverse event. At the right are those that more patients had with the high dose than
with placebo. The higher the point, the smaller is the p value:

```python
two_groups = {"TRT01A": ["Placebo", "High Dose"]}
safety.plot.volcano(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    levels=two_groups,
    compare="Placebo",
    named=6,
    labels={"AEDECOD": "Adverse event"},
)
```

The dashed line stands at p = 0.05, and `p_line=0.01` moves it. With so many tests, a few small
p values come by chance. Use the figure to find what to look at, not as a proof.

## Two groups back to back

Both sides have the same scale. Each patient counts once, at the worst severity:

```python
safety.plot.butterfly(
    adae,
    "AEDECOD",
    where={"TRTEMFL": "Y"},
    levels={**two_groups, "AESEV": ["MILD", "MODERATE", "SEVERE"]},
    stack="AESEV",
    at_least="8%",
    labels={"AEDECOD": "Adverse event", "AESEV": "Severity"},
)
```

Without `stack=`, each side is one plain bar.

## Parameters

Every parameter with its default: [`ts.plot.forest`](../../reference/plot/forest.md), [`ts.plot.dots`](../../reference/plot/dots.md),
[`ts.plot.volcano`](../../reference/plot/volcano.md), [`ts.plot.butterfly`](../../reference/plot/butterfly.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
