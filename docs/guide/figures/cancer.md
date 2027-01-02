# Tumor response in oncology trials

Three standard figures for oncology trials. The data of these 160 subjects are simulated.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    labels={
        "BESTCHG": "Best change in tumor size (%)",
        "BOR": "Best response",
        "TRTDURM": "Months",
        "USUBJID": "Subject",
    },
)
```

## Waterfall plot: best change of each subject

`BESTCHG` is the best percent change of the tumor size, and `BOR` the best response that the
investigator recorded:

```python
(
    patients.plot.waterfall("BESTCHG", color="BOR")
    .add_refline(y=20, label="+20%")
    .add_refline(y=-30, label="-30%")
    .add_footnote(
        {
            "CR": "complete response",
            "PR": "partial response",
            "SD": "stable disease",
            "PD": "progressive disease",
        }
    )
)
```

The color shows the recorded response, not the height of the bar. A subject with a new lesion has
progressive disease (PD) even if the tumors measured at baseline shrink. The note gives the number of
subjects who are not shown. `.add_footnote()` with a dictionary explains the abbreviations.

`marks` puts a symbol at the end of a bar, here for a subset of the subjects:

```python
patients.plot.waterfall(
    "BESTCHG",
    color="BOR",
    where={"STAGE": "III", "TRT01P": "New drug"},
    marks={
        "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}},
        "Died": {"where": {"DTHMONTH": ">0"}},
    },
)
```

## Swimmer plot: course of each subject

Each subject has one bar, the longest first. `marks` adds events to the bars, and the names in the dictionary
appear in the legend. `ongoing` puts an arrow at the end of the bars that are not finished:

```python
adrs = pd.read_csv("data/cancer_adrs.csv")
patients.plot.swimmer(
    "TRTDURM",
    where={"TRT01P": "New drug", "STAGE": "III"},
    color="BOR",
    marks={"Response": {"data": adrs, "day": "STARTM"}, "Death": "DTHMONTH"},
    ongoing={"EOTSTT": "ONGOING"},
    time_unit="months",
    per_page=30,
)
```

| Key in `marks` | Value | Default |
|---|---|---|
| `"data"` | The data set with the event | The subject-level data |
| `"day"` | The variable with the time of the event | The end of the bar |
| `"where"` | The rows to include | All rows |
| `"keep"` | `"first"` or `"last"` event of each subject | All events |
| `"split"` | A variable. Each of its values gets its own symbol | One symbol |

To change a symbol or its color, call `.marks()` with the name of the event:
`.marks(group="Response", marker="star", color="green")`.

A picture shows up to 20 subjects. The others are in further pictures, divided evenly. `per_page` sets
another number, here 30, so all 28 subjects are in one picture.

## Spider plot: change over time

```python
adtr = pd.read_csv("data/cancer_adtr.csv")
patients.plot.spider(
    adtr,
    "PCHG",
    x="MONTH",
    panels="TRT01P",
    color="BOR",
    labels={"PCHG": "Change in tumor size (%)", "MONTH": "Months"},
)
```

`highlight` emphasizes the lines of selected subjects and shows the others in gray. Write their ids as in
the data, for example `highlight=["C-028", "C-114"]`. `marks` puts events on the lines, such as a new
lesion.

## Parameters

All parameters: [`ts.plot.waterfall`](../../reference/plot/waterfall.md), [`ts.plot.swimmer`](../../reference/plot/swimmer.md), [`ts.plot.spider`](../../reference/plot/spider.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
