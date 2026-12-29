# How long until it happened?

The share of people with, or still without, an event over time. The patients of the first figure are
made up, those of the second took part in a real trial.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)
```

## Survival curves

```python
adtte = pd.read_csv("data/cancer_adtte.csv")
overall = patients.survival(
    adtte, time={"AVAL": "Survival"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
overall.compare("Chemotherapy").plot(  # New drug against Chemotherapy
    x_axis={"ticks": "every 6", "label": "Months"}, y_axis={"label": "Alive"}
)
```

The numbers below the curves say how many patients are still watched. `bands=True` adds the
interval around each curve.

### Change how it looks

Each group can have its own `colors=`, `line_types=` and `symbols=`. The symbols stand where a patient was last seen
alive. `legend="top"` moves the block with the numbers above the curves:

```python
overall.compare("Chemotherapy").plot(
    x_axis={"ticks": "every 6", "label": "Months"},
    y_axis={"label": "Alive"},
    legend="top",
    colors={"Chemotherapy": "#666666", "New drug": "#c0392b"},
    line_types={"Chemotherapy": "dotted", "New drug": "solid"},
    symbols={"Chemotherapy": "circle", "New drug": "triangle"},
)
```

| You want | You write |
|---|---|
| Only some of the numbers, in your order | `legend_numbers=["median", "hazard ratio"]`. There are also `"events"` and `"p"`. `"p"` needs `.p_values()` before `.plot()` |
| Only the names | `legend_numbers=False` |
| Nothing at all | `legend=False` |
| The same symbol for all groups | `symbols="plus"` |
| No symbols, no dotted lines at the median | `censored=False`, `medians=False` |
| No numbers below the curves | `numbers_below=False` |

## When another event can come first

A patient who stopped the treatment for another reason cannot stop because of an adverse event any more.
A survival curve ignores that and shows too many. This figure allows for it:

```python
trial = pd.read_csv("data/adsl.csv")
other = [
    reason for reason in trial["DCSREAS"].dropna().unique() if reason != "Adverse event"
]
ts.plot.cumulative_incidence(
    trial,
    id="USUBJID",
    by="TRT01A",
    time="TRTDURD",
    event={"Stopped because of an adverse event": {"DCSREAS": "Adverse event"}},
    competing={"Stopped for another reason": {"DCSREAS": other}},
    time_unit="days",
    x_axis={"ticks": "every 28", "max": 196, "label": "Days"},
)
```

`event=` is what you count, and `competing=` is what can come first. Everybody else was still in
treatment when last seen. `at=84` adds the percent at day 84 to the legend.

## Parameters

Every parameter with its default: [`ts.plot.survival`](../../reference/plot/survival.md), [`ts.plot.cumulative_incidence`](../../reference/plot/cumulative_incidence.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
