# Figures for cancer trials

Three figures that nearly every cancer trial shows. These 160 patients are made up.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)
```

## Waterfall: the best change of each patient

```python
patients.plot.waterfall(
    value="BESTCHG",
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    y_lines={20: "+20%", -30: "-30%"},
    y_axis={"label": "Best change of the tumor size (%)"},
)
```

The color comes from the response that the doctor recorded, never from the height of the bar. A
patient with a new tumor has a "PD" even when the old one shrinks. The note counts the patients
who are not shown.

## Swimmer: what happened to each patient

One lane for each patient, the longest first. `marks=` puts events into the lanes. The name that
you write is the name in the legend:

```python
adrs = pd.read_csv("data/cancer_adrs.csv")
patients.plot.swimmer(
    bars="TRTDURM",
    where={"TRT01P": "New drug", "STAGE": "III"},
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    labels={"BOR": "Best response"},
    left_columns={"USUBJID": "Patient"},
    per_page=30,
    marks={
        "Response": {"data": adrs, "day": "STARTM", "symbol": "triangle"},
        "Death": {"day": "DTHMONTH", "symbol": "square", "color": "black"},
        "Treatment goes on": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
    x_axis={"label": "Months"},
)
```

| Word in `marks=` | What it says | If you leave it out |
|---|---|---|
| `"data"` | The table with the event | The table of the patients |
| `"day"` | The column with the day | The end of the bar |
| `"where"` | Which rows | All rows |
| `"keep"` | `"first"` or `"last"` for each patient | All of them |
| `"split"` | A column. Each of its values gets its own symbol | One symbol |
| `"symbol"` | `circle` `triangle` `down` `diamond` `square` `cross` `star` `plus` `line` `arrow` | Chosen for you |
| `"color"`, `"fill"` | A name or `"#c8553d"`. `"fill": False` gives an empty symbol | Chosen for you |

The arrow says that the treatment goes on. More than 25 lanes go on a second page.

## Spider: the change over time

```python
adtr = pd.read_csv("data/cancer_adtr.csv")
patients.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    panels="TRT01P",
    x_axis={"label": "Months"},
    y_axis={"label": "Change of the tumor size (%)"},
)
```

`highlight=["..."]` makes the lines of a few patients strong, and the others grey.

## Parameters

Every parameter with its default: [`ts.plot.waterfall`](../../reference/plot/waterfall.md), [`ts.plot.swimmer`](../../reference/plot/swimmer.md), [`ts.plot.spider`](../../reference/plot/spider.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
