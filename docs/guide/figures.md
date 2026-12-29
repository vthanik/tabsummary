# Figures

A figure is made from the same numbers as a table. You name the columns, and the package
counts, draws, and writes the notes.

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
    y_axis={"label": "Best change of the tumor size (%)"},
)
```

Each bar is one patient. These 160 patients are made up.

There are two ways to start:

- `patients.plot.waterfall(...)` draws the people that you named once.
- `ts.plot.waterfall(data, ...)` draws any data frame. [That is shorter for an
  article](#use-it-for-an-article).

A table of survival times, a comparison and a model draw themselves with `.plot()`.

## Which figure?

| You want to show | Figures |
|---|---|
| [How long until it happened?](figures/time-to-event.md) | [`survival`](../reference/plot/survival.md), [`cumulative_incidence`](../reference/plot/cumulative_incidence.md) |
| [How large is the difference?](figures/effects.md) | [`forest`](../reference/plot/forest.md), [`dots`](../reference/plot/dots.md), [`volcano`](../reference/plot/volcano.md), [`butterfly`](../reference/plot/butterfly.md) |
| [Tumor size and time in a cancer trial](figures/cancer.md) | [`waterfall`](../reference/plot/waterfall.md), [`swimmer`](../reference/plot/swimmer.md), [`spider`](../reference/plot/spider.md) |
| [Values over time](figures/over-time.md) | [`means`](../reference/plot/means.md), [`lines`](../reference/plot/lines.md), [`concentration`](../reference/plot/concentration.md) |
| [Counts and shapes](figures/counts.md) | [`bars`](../reference/plot/bars.md), [`histogram`](../reference/plot/histogram.md), [`boxplot`](../reference/plot/boxplot.md), [`ecdf`](../reference/plot/ecdf.md), [`heatmap`](../reference/plot/heatmap.md) |
| [Two numbers against each other](figures/two-numbers.md) | [`scatter`](../reference/plot/scatter.md), [`bland_altman`](../reference/plot/bland_altman.md), [`dose_response`](../reference/plot/dose_response.md), [`roc`](../reference/plot/roc.md), [`qq`](../reference/plot/qq.md) |
| [Laboratory values](figures/laboratory.md) | [`shift`](../reference/plot/shift.md), [`hys_law`](../reference/plot/hys_law.md) |
| [One patient](figures/one-subject.md) | [`timeline`](../reference/plot/timeline.md), [`profile`](../reference/plot/profile.md) |
| [Flow, sets and gaps](figures/flow.md) | [`flow`](../reference/plot/flow.md), [`sankey`](../reference/plot/sankey.md), [`sunburst`](../reference/plot/sunburst.md), [`venn`](../reference/plot/venn.md), [`upset`](../reference/plot/upset.md), [`missing`](../reference/plot/missing.md) |

## Change anything

The same words work in every figure:

| You want | You write |
|---|---|
| Colors | `colors={"CR": "#1b7f5a"}` |
| Line types | `line_types={"Placebo": "dotted", "Drug": "solid"}`, or `"dashed"`, `"dash-dot"`, `"long dash"` |
| Symbols | `symbols={"Placebo": "circle", "Drug": "triangle"}` |
| Order and names | `levels={"BOR": ["CR", "PR", "SD", "PD"]}` |
| An axis | `x_axis={"ticks": "every 3", "label": "Months", "min": 0, "max": 24}` |
| A log axis | `y_axis={"scale": "log"}` |
| All visits at the same distance | `x_axis={"scale": "steps"}` |
| Lines with a text | `x_lines={12: "End of dosing"}`, `y_lines={0: ""}` |
| A small figure for each value | `panels="SEX"` |
| Numbers below | `numbers_below=["at risk", "events"]` |
| The legend at another place | `legend="top"` or `"right"`, or `False` for none |
| The size in inches | `size=(7.2, 3.9)` |
| A decimal comma | `decimal_mark=","` |

For anything else, `figure.axes` is the normal object of matplotlib.

## Save it

```{.python .skip}
figure = patients.plot.waterfall(value="BESTCHG")
figure.save("figure.png")
figure.save("figure.pdf")
figure.save("figure.svg")
```

`figure.numbers` holds every number that is drawn, and `figure.notes` the notes.
[Put it on a page with a title](files.md#figures).

## Use it for an article

Any data frame works, without `subject_data`. Name the columns in the call:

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

All figures and their words are on [the reference pages](../reference/plot/index.md).
