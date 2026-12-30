# Figures

A figure is a function of `ts.plot`, or of the subjects of a study: `safety.plot.means(...)`. A survival table, a
comparison and a model also draw their own figure: `table.plot()`.

| The user wants | Function |
|---|---|
| Survival curves with the numbers at risk | `survival_table.plot()` or `.plot.survival` |
| Hazard ratios in subgroups, effects with intervals | `comparison.subgroups([...]).plot()` or `.plot.forest` |
| Means at each visit | `.plot.means` |
| A line for each subject | `.plot.lines` |
| Drug concentration | `.plot.concentration` |
| Best change in tumor size | `.plot.waterfall` |
| Time on treatment, a lane for each subject | `.plot.swimmer` |
| Change in tumor size over time | `.plot.spider` |
| Competing events | `.plot.cumulative_incidence` |
| Adverse events with the risk difference | `.plot.dots` |
| Percent in each category | `.plot.bars` |
| Distribution | `.plot.boxplot`, `.plot.histogram`, `.plot.ecdf` |
| Two numbers | `.plot.scatter`, `.plot.pairs` |
| Agreement of two methods | `.plot.bland_altman` |
| Diagnostic test | `.plot.roc` |
| Liver safety | `.plot.hys_law` |
| Baseline against a later value | `.plot.shift` |
| Flow of the subjects (CONSORT) | `.plot.flow` |
| All data of one subject | `.plot.profile`, `.plot.timeline` |

Others: `butterfly`, `dose_response`, `hazard`, `heatmap`, `missing`, `qq`, `radar`, `sankey`, `states`,
`sunburst`, `upset`, `venn`, `volcano`. The page of each one has all parameters with pictures:
<https://vthanik.github.io/tabsummary/reference/plot/survival.html>, with the name in the address.

## Survival curves

```python
import pandas as pd
import tabsummary as ts

cancer = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
trial = ts.subject_data(
    cancer,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"TRT01P": "Treatment", "USUBJID": "Subject", "SEX": "Sex", "STAGE": "Stage"},
)
overall = trial.survival(
    adtte, time={"AVAL": "Months"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
figure = overall.compare("Chemotherapy").plot(
    x_axis={"ticks": "every 6", "label": "Months"}, y_axis={"label": "Alive (%)"}
)
```

The numbers at risk stand below the ticks of the axis: `"every 3"` prints them every 3 months.

## Forest plot of subgroups

A subgroup is a column of the subjects. For "65 or older", make the column first with pandas.

```python
effects = overall.compare("Chemotherapy", "hazard ratio (ci)").subgroups(["SEX", "STAGE"])
figure = effects.plot(favors=("New drug", "Chemotherapy"))
```

## Means at each visit

```python
adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
figure = safety.plot.means(
    advs,
    "CHG",
    time="AVISIT",
    panels="PARAM",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    y_axis={"label": "Change from baseline"},
)
```

## Drug concentration

The groups are those of the subjects. `below` says what to do with a value below the limit of the laboratory, and
`below_where` which rows these are:

```python
adpc = pd.read_csv("data/adpc.csv")
treated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"TRT01A": ["Low Dose", "High Dose"]}
)
figure = treated.plot.concentration(
    adpc,
    "AVAL",
    time="HOUR",
    stats="mean (sd)",
    below="zero",
    below_where={"AVALC": "<BLQ"},
    scale="log",
    x_axis={"label": "Hours"},
    y_axis={"label": "Concentration (ug/mL)"},
)
```

## Swimmer plot

`marks` are the events in the lane of a subject, from the subjects or from another data set:

```python
adrs = pd.read_csv("data/cancer_adrs.csv")
figure = trial.plot.swimmer(
    "TRTDURM",
    time_unit="months",
    marks={
        "Start of response": {"data": adrs, "day": "STARTM", "symbol": "triangle"},
        "Death": {"day": "DTHMONTH", "symbol": "diamond"},
    },
    per_page=40,
)
```

With more than about 50 subjects on a page, the ids do not fit: use `left_columns=False`.

## Waterfall plot

```python
figure = trial.plot.waterfall(
    value="BESTCHG",
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    y_lines={20: "+20%", -30: "-30%"},
    y_axis={"label": "Best change in tumor size (%)"},
)
```

## Parameters that most figures share

| Parameter | Example |
|---|---|
| `x_axis`, `y_axis` | `{"label": "Weeks", "min": 0, "max": 24, "ticks": "every 4"}`, also a list of numbers or a dictionary with your own words |
| `x_lines`, `y_lines` | `{0: "First dose"}` |
| `panels`, `panel_columns` | `panels="PARAM"` |
| `colors` | `{"Placebo": "gray", "High Dose": "navy"}` |
| `labels` | `{"TRT01P": "Treatment"}`: the name of a column on an axis, above a column of text or as the title of a legend. Without it, the figure prints the name of the column |
| `legend` | `"bottom"`, `"right"`, `"top right"`, `False`. With a title: `{"title": "Treatment", "position": "right"}`; `{"title": ""}` removes the title |
| `texts` | `{"Events": "Milestones"}` replaces any printed text, `{"Events": ""}` removes it |
| `size` | Width and height in inches: `(8, 4.5)` |

## Save a figure

```python
import tabreport as tr

figure.save("means.png")  # a picture
tr.figure(figure).title("Figure 14.3.1", "Change from baseline").save("means.pdf")
```

A figure and its table in one file, each on its own page:

```python
table = overall.compare("Chemotherapy")
tr.save(
    [
        tr.Report(table).title("Table 14.2.1", "Overall survival"),
        tr.figure(table.plot()).title("Figure 14.2.1", "Overall survival"),
    ],
    "survival.pdf",
)
```

Look at the picture before you hand it over: does a label cover another one, is the axis named, is the order of
the groups right?
