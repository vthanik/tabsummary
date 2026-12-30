# Tumor response in oncology trials

Three standard figures for oncology trials. The data of these 160 patients are simulated.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage", "ECOG": "ECOG score"},
)
```

## Waterfall plot: best change of each patient

```python
patients.plot.waterfall(
    value="BESTCHG",
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    y_lines={20: "+20%", -30: "-30%"},
    y_axis={"label": "Best change in tumor size (%)"},
)
```

The color shows the recorded best response, not the height of the bar. A patient with a new lesion has
progressive disease (PD) even if the target lesions shrink. The footnote gives the number of patients
who are not shown.

## Swimmer plot: course of each patient

Each patient has one bar, the longest first. `marks` adds events to the bars. The names in the dictionary
appear in the legend:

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
        "Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}, "symbol": "arrow"},
    },
    x_axis={"label": "Months"},
)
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
    "MONTH",
    panels="TRT01P",
    x_axis={"label": "Months"},
    y_axis={"label": "Change in tumor size (%)"},
)
```

`highlight` emphasizes the lines of selected patients and shows the others in gray. Write their ids as in
the data, for example `highlight=["C-028", "C-114"]`.

## Parameters

All parameters: [`ts.plot.waterfall`](../../reference/plot/waterfall.md), [`ts.plot.swimmer`](../../reference/plot/swimmer.md), [`ts.plot.spider`](../../reference/plot/spider.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
