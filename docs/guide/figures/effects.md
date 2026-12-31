# Size of an effect

Each point is an estimate, and the line through it is the 95% confidence interval. If the line crosses the
value for no effect, the data are also compatible with no effect.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)
```

## Forest plots

Hazard ratios in subgroups:

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
overall = patients.survival(
    adtte, time={"AVAL": "Survival"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
# New drug against Chemotherapy
effect = overall.compare("Chemotherapy", "hazard ratio (ci)")
effect.subgroups(["SEX", "STAGE", "ECOG"]).plot(
    favors=("New drug better", "Chemotherapy better")
)
```

Each square is a hazard ratio, and the line its 95% confidence interval. The diamond is the result of all
patients. An interval that crosses the line at 1 is also compatible with no effect.

Results of a regression model:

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

`ts.plot.forest` draws existing results from a data frame. Name the columns with the row name, the
estimate and the two limits. `columns` prints more of your data beside the names:

```python
results = pd.DataFrame({
    "trial": ["Trial 1", "Trial 2", "Trial 3", "All trials"],
    "patients": [212, 98, 341, 651],
    "ratio": [0.74, 0.91, 0.68, 0.73],
    "from": [0.55, 0.58, 0.53, 0.61],
    "to": [0.99, 1.43, 0.87, 0.87],
})
trials = ts.plot.forest(
    results,
    label="trial",
    estimate="ratio",
    low="from",
    high="to",
    overall="All trials",
    columns={"patients": "Patients"},
    measure="Hazard ratio",
)
trials
```

A method changes the part with its name. Here, the estimates move beside the names, and the axis gets
other limits:

```python
trials.text_columns({"estimate": "HR (95% CI)"}, loc="left").x_axis(
    limits=(0.5, 2), ticks=[0.5, 1, 2]
)
```

## Adverse events compared with placebo

The left panel shows the percentage of patients in each group, and the right panel the difference from
placebo. The largest difference is at the top:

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

`measure="risk ratio"` shows the ratio instead of the difference. `heading` groups the events by a
column, for example the preferred terms by system organ class with `heading="AEBODSYS"`.

## Volcano plot of all adverse events

Each point is an adverse event. Events that are more frequent with the high dose are on the right, and
those that are more frequent with placebo on the left. A higher point means a smaller p-value:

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

The dashed line marks p = 0.05. `p_line=0.01` moves it. With this many tests, some small p-values occur by
chance. The figure helps to find events for closer review, and it does not prove a difference.

## Butterfly plot of two groups

Both sides have the same scale. Each patient is counted once per event, at the maximum severity:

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

Without `stack`, each bar has a single color.

## Parameters

All parameters: [`ts.plot.forest`](../../reference/plot/forest.md), [`ts.plot.dots`](../../reference/plot/dots.md),
[`ts.plot.volcano`](../../reference/plot/volcano.md), [`ts.plot.butterfly`](../../reference/plot/butterfly.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance). For the parts of a
forest plot, see [Change a figure](../../reference/figure.md).
