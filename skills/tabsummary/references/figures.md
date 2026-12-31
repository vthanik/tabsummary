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
| Hazard over time | `.plot.hazard` |
| Adverse events with the risk difference | `.plot.dots` |
| Two groups back to back, event by event | `.plot.butterfly` |
| Difference and p-value of every event | `.plot.volcano` |
| Percentages or means as colored cells, correlations | `.plot.heatmap` |
| Percent in each category, on spokes | `.plot.radar` |
| Percent in each category | `.plot.bars` |
| Distribution | `.plot.boxplot`, `.plot.histogram`, `.plot.ecdf` |
| Two numbers | `.plot.scatter`, `.plot.pairs` |
| Response at each dose, with a fitted curve | `.plot.dose_response` |
| Does a variable follow a normal distribution? | `.plot.qq` |
| Agreement of two methods | `.plot.bland_altman` |
| Diagnostic test | `.plot.roc` |
| Liver safety | `.plot.hys_law` |
| Baseline against a later value | `.plot.shift` |
| Share of the subjects in each state over time | `.plot.states` |
| Who changed from one category to another | `.plot.sankey` |
| Nested categories as rings, such as the order of the treatments | `.plot.sunburst` |
| Which conditions occur together | `.plot.venn` for 2 or 3, `.plot.upset` for more |
| Missing values | `.plot.missing` |
| Flow of the subjects (CONSORT) | `.plot.flow` |
| All data of one subject | `.plot.profile`, `.plot.timeline` |
| Several figures in one, with A, B, C | `ts.plot.combine([[a, b], [c]], letters=True)` |
| Your own numbers, already calculated | `ts.plot.Figure(data, x="week", by="arm").add_line(y="mean", low="low", high="high")` |

The page of each one has all parameters with pictures:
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
figure = (
    overall.compare("Chemotherapy")
    .plot()
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)
```

The numbers at risk stand below the ticks of the axis: `"every 3"` prints them every 3 months.

## Forest plot of subgroups

A subgroup is a column of the subjects. For "65 or older", make the column first with pandas.

```python
effects = overall.compare("Chemotherapy", "hazard ratio (ci)").subgroups(["SEX", "STAGE"])
figure = effects.plot(favors=("New drug better", "Chemotherapy better"))
```

## Means at each visit

```python
adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
figure = safety.plot.means(
    advs,
    "CHG",
    x="AVISIT",
    panels="PARAM",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    labels={"CHG": "Change from baseline"},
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
figure = (
    treated.plot.concentration(
        adpc,
        "AVAL",
        x="HOUR",
        stats="mean (sd)",
        below="zero",
        below_where={"AVALC": "<BLQ"},
    )
    .x_axis(label="Hours")
    .y_axis(label="Concentration (ug/mL)", scale="log")
)
```

## Swimmer plot

`marks` are the events in the lane of a subject: a column of the subjects, or a dictionary for another data set.
`ongoing` is a condition: an arrow stands at the end of these lanes. `columns` stand beside the lanes:

```python
adrs = pd.read_csv("data/cancer_adrs.csv")
figure = trial.plot.swimmer(
    "TRTDURM",
    color="BOR",
    marks={"Start of response": {"data": adrs, "day": "STARTM"}, "Death": "DTHMONTH"},
    ongoing={"EOTSTT": "ONGOING"},
    columns={"AGE": "Age"},
    time_unit="months",
    per_page=40,
).marks(group="Death", marker="diamond")
```

With more than 50 subjects in a picture the names have no room: they are left out, and a note says so.

## Waterfall and spider plot

```python
figure = (
    trial.plot.waterfall(
        "BESTCHG",
        color="BOR",
        levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
        marks={"Treatment ongoing": {"where": {"EOTSTT": "ONGOING"}}},
    )
    .add_refline(y=20, label="+20%")
    .add_refline(y=-30, label="-30%")
    .y_axis(label="Best change in tumor size (%)")
)
adtr = pd.read_csv("data/cancer_adtr.csv")
figure = trial.plot.spider(adtr, "PCHG", x="MONTH", color="BOR")
```

- `.data_labels()` puts the value at each bar. `pair="AVISIT"` draws two bars side by side.
- `highlight=["C-028"]` in `spider` names one line and makes the others gray.
- The bars start at 0, so `.y_axis(limits=...)` must hold 0.

## Change the look

What changes a number is an argument of the function. How the figure looks is a method behind it, with the name of
the part. A method returns a new figure, so keep the result: `figure = figure.legend("bottom")`.

| Method | Example |
|---|---|
| Axis | `.x_axis(label="Weeks", limits=(0, 24), ticks="every 4", rotation=45)`, `.y_axis(scale="log")` |
| Line at a value | `.add_refline(x=12, label="Primary analysis")` |
| One group | `.group("Placebo", color="gray", linewidth=2)` |
| Legend | `.legend("upper right")`, `.legend("bottom", title="Treatment")`, `.legend(visible=False)` |
| Numbers below the plot | `.axis_table("at risk", "events")` |
| Printed statistics | `.stats(visible=False)` |
| Texts | `.texts({"Number at risk": "Patients at risk"})`; an empty text removes it |
| Letters | `.font("Arial", fontsize=8)` |
| Size | `.layout(width=7, height=4.5)` in inches, or `width="89mm"` |
| Grid and border | `.grid()`, `.grid(visible=False)`, `.border()` |

In the function: `panels="PARAM"` draws a plot for each value, `labels={"TRT01P": "Treatment"}` gives a column its
printed name. `figure.show(names=True)` shows the name of each part of this figure. The numbers are in
`figure.numbers`, the statistics in `figure.results`.

A part that belongs to the data, such as the line of a fit, needs its argument first: `fit="linear"` in the function,
then `.fit_lines(color="gray")`. The error says which one is missing.

## One look for all figures

```python
STUDY = ts.plot.Theme().font("Arial", fontsize=8).border().group("Placebo", color="gray")
study = safety.plot_theme(STUDY)  # every figure of study has this look
figure = study.plot.boxplot("AGE", labels={"AGE": "Age (years)"})
```

## Several figures in one

Make each figure first, with its changes, then combine them. The result has only `.save()` and `.layout()`:

```python
curves = overall.compare("Chemotherapy").plot().x_axis(label="Months", ticks="every 6")
both = ts.plot.combine([[curves, trial.plot.waterfall("BESTCHG")]], letters=True)
both.layout(width="183mm").save("figure-1.pdf")
```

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
