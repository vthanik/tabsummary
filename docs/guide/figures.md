# Figures

Figures use the same data, conditions and labels as tables. Name the columns, and the package calculates
the statistics, draws the figure and adds the footnotes.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)

patients.plot.waterfall(
    value="BESTCHG",
    color="BOR",
    levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]},
    y_axis={"label": "Best change in tumor size (%)"},
)
```

Each bar is one patient. The data of these 160 patients are simulated.

There are two ways to create a figure:

- `patients.plot.waterfall(...)` uses the population that you defined once.
- `ts.plot.waterfall(data, ...)` uses any data frame. [This is shorter for an
  article](#use-it-for-an-article).

Survival tables, comparisons and models also have a `.plot()` method.

## Choose a figure

| Purpose | Figures |
|---|---|
| [Time to an event](figures/time-to-event.md) | [`survival`](../reference/plot/survival.md), [`cumulative_incidence`](../reference/plot/cumulative_incidence.md) |
| [Size of an effect](figures/effects.md) | [`forest`](../reference/plot/forest.md), [`dots`](../reference/plot/dots.md), [`volcano`](../reference/plot/volcano.md), [`butterfly`](../reference/plot/butterfly.md) |
| [Tumor response in oncology trials](figures/cancer.md) | [`waterfall`](../reference/plot/waterfall.md), [`swimmer`](../reference/plot/swimmer.md), [`spider`](../reference/plot/spider.md) |
| [Values over time](figures/over-time.md) | [`means`](../reference/plot/means.md), [`lines`](../reference/plot/lines.md), [`concentration`](../reference/plot/concentration.md) |
| [Counts and distributions](figures/counts.md) | [`bars`](../reference/plot/bars.md), [`histogram`](../reference/plot/histogram.md), [`boxplot`](../reference/plot/boxplot.md), [`ecdf`](../reference/plot/ecdf.md), [`heatmap`](../reference/plot/heatmap.md) |
| [Relationship between two variables](figures/two-numbers.md) | [`scatter`](../reference/plot/scatter.md), [`bland_altman`](../reference/plot/bland_altman.md), [`dose_response`](../reference/plot/dose_response.md), [`roc`](../reference/plot/roc.md), [`qq`](../reference/plot/qq.md) |
| [Laboratory values](figures/laboratory.md) | [`shift`](../reference/plot/shift.md), [`hys_law`](../reference/plot/hys_law.md) |
| [Individual patients](figures/one-subject.md) | [`timeline`](../reference/plot/timeline.md), [`profile`](../reference/plot/profile.md) |
| [Patient flow, overlap and missing data](figures/flow.md) | [`flow`](../reference/plot/flow.md), [`sankey`](../reference/plot/sankey.md), [`sunburst`](../reference/plot/sunburst.md), [`venn`](../reference/plot/venn.md), [`upset`](../reference/plot/upset.md), [`missing`](../reference/plot/missing.md) |

## Change the appearance

Most figures share these parameters:

| Setting | Code |
|---|---|
| Colors | `colors={"CR": "#1b7f5a"}` |
| Line types | `line_types={"Placebo": "dotted", "Drug": "solid"}`. Also `"dashed"`, `"dash-dot"` and `"long dash"` |
| Symbols | `symbols={"Placebo": "circle", "Drug": "triangle"}` |
| Order and labels of the categories | `levels={"BOR": ["CR", "PR", "SD", "PD"]}` |
| Axis ticks, label and range | `x_axis={"ticks": "every 3", "label": "Months", "min": 0, "max": 24}` |
| Logarithmic axis | `y_axis={"scale": "log"}` |
| Visits at equal distances | `x_axis={"scale": "steps"}` |
| Reference lines with a label | `x_lines={12: "End of dosing"}`, `y_lines={0: ""}` |
| One panel per category | `panels="SEX"` |
| Numbers below the axis | `numbers_below=["at risk", "events"]` |
| Position of the legend | `legend="top"` or `"right"`, or `False` for no legend |
| Size in inches | `size=(7.2, 3.9)` |
| Decimal comma | `decimal_mark=","` |

For any other change, `figure.axes` gives access to the Matplotlib axes.

## Save a figure

```{.python .skip}
figure = patients.plot.waterfall(value="BESTCHG")
figure.save("figure.png")
figure.save("figure.pdf")
figure.save("figure.svg")
```

`figure.numbers` contains the values that are drawn, and `figure.notes` the footnotes. To add a title
and page layout, see [Figures on a page](files.md#figures).

## Use it for an article

Any data frame works without `subject_data`. Name the columns in the call:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.means(
    chicks,
    "weight",
    time="day",
    by="diet",
    id="chick",
    x_axis={"label": "Day"},
    y_axis={"label": "Weight (g)"},
)
```

## Parameters

All figures and their parameters: [API reference](../reference/plot/index.md).
