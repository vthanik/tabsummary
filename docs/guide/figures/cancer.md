# Tumor response in oncology trials

Three standard figures for oncology trials. The data of these 160 patients are simulated.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={
        "BESTCHG": "Best change in tumor size (%)",
        "BOR": "Best response",
        "SEX": "Sex",
        "STAGE": "Stage",
        "ECOG": "ECOG score",
    },
)
```

## Waterfall plot: best change of each patient

`BESTCHG` is the best percent change of the tumor size, and `BOR` the best response that the
investigator recorded:

```python
patients.plot.waterfall("BESTCHG", color="BOR").add_refline(
    y=20, label="+20%"
).add_refline(y=-30, label="-30%")
```

The color shows the recorded response, not the height of the bar. A patient with a new lesion has
progressive disease (PD) even if the tumors measured at the start shrink. The note gives the number of
patients who are not shown.

`marks` puts a symbol at the end of a bar, here for a subset of the patients:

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

## Swimmer plot: course of each patient

Each patient has one bar, the longest first. `marks` adds events to the bars, and the names in the dictionary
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
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    labels={"USUBJID": "Patient", "BOR": "Best response"},
    per_page=30,
).x_axis(label="Months")
```

| Key in `marks` | Value | Default |
|---|---|---|
| `"data"` | The data set with the event | The subject-level data |
| `"day"` | The column with the time of the event | The end of the bar |
| `"where"` | The rows to include | All rows |
| `"keep"` | `"first"` or `"last"` event of each patient | All events |
| `"split"` | A column. Each of its values gets its own symbol | One symbol |
| `"symbol"` | `circle` `triangle` `down` `diamond` `square` `cross` `star` `plus` `line` `arrow` | Assigned automatically |
| `"color"`, `"fill"` | A color name or `"#c8553d"`. `"fill": False` gives an open symbol | Assigned automatically |

The arrow marks patients whose treatment is ongoing. With more than 25 patients per page, the figure
continues on another page. `per_page` changes this number.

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

`highlight` emphasizes the lines of selected patients and shows the others in gray. Write their ids as in
the data, for example `highlight=["C-028", "C-114"]`. `marks` puts events on the lines, such as a new
lesion.

## Parameters

All parameters: [`ts.plot.waterfall`](../../reference/plot/waterfall.md), [`ts.plot.swimmer`](../../reference/plot/swimmer.md), [`ts.plot.spider`](../../reference/plot/spider.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
