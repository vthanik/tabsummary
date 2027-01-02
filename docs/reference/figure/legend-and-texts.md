# Legend and texts

The legend, the names of the groups, and every text around the data. The examples change these curves of
228 patients with lung cancer:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
plot = ts.plot.survival(
    lung,
    time="days",
    event={"died": 1},
    by="sex",
    time_unit="days",
    display_unit="months",
).add_comparison("hazard ratio (ci)", "p-value", reference="Men")
plot
```

## `legend`

{{method legend}}

**Examples**

In a corner of the plot:

```python
plot.legend("upper right")
```

Above the plot, with a title. In one row the title stands before the names, with `ncols=1` above them:

```python
plot.add_stats(visible=False).legend("top", title="Sex")
```

```python
plot.add_stats(visible=False).legend("top", title="Sex", ncols=1)
```

With a line around it, here or outside the plot:

```python
plot.add_stats(visible=False).legend("upper right", border=True)
```

The name of each group at its line, if all have room there. Otherwise the legend stays:

```python
plot.add_stats(visible=False).legend("lines")
```

At a place of your own, from `(0, 0)` at the lower left to `(1, 1)`:

```python
plot.legend((0.45, 0.8))
```

Without a legend. The results stay, in a corner:

```python
plot.add_stats(loc="upper right").legend(visible=False)
```

## `colorbar`

{{method colorbar}}

**Examples**

In a [heat map](../plot/heatmap.md), the color of a cell shows its number:

```python
penguins = pd.read_csv("data/penguins.csv")
columns = ["bill_length", "bill_depth", "flipper_length", "body_mass"]
cells = ts.plot.heatmap(penguins, columns)
cells
```

The color bar at the right, with another label and larger letters:

```python
cells.colorbar("right", label="r", fontsize=9)
```

Other limits, so that small correlations differ more. A note says how many cells are beyond them:

```python
cells.colorbar(limits=(-0.6, 0.6))
```

Its numbers, and your own colors:

```python
cells.colorbar(ticks="every 0.25", colors=["#5E3C99", "white", "#E66101"])
```

Without it, the numbers in the cells are enough:

```python
cells.colorbar(visible=False)
```

## `group`

{{method group}}

**Examples**

One group in gray, the other thicker. The curve, its marks and the legend change together:

```python
(
    plot.group("Men", color="gray", linestyle="dashed")
    .group("Women", color="#1D4E9E", linewidth=2.5)
)
```

A name that is not there:

```{.python .error}
plot.group("Womn", color="gray")
```

## `groups`

{{method groups}}

**Examples**

All groups at once, in the order of the legend:

```python
plot.groups(
    colors=["black", "gray"],
    linestyles=["solid", "dashed"],
    markers=["circle", "open circle"],
)
```

One group is different. `.group()` wins, before or after the list:

```python
plot.groups(colors=["black", "gray"]).group("Women", color="firebrick")
```

For a print without colors:

```python
liver = pd.read_csv("data/liver.csv")
boxes = ts.plot.boxplot(liver, "albumin", by="stage")
boxes.groups(colors=["white"] * 4, hatches=["", "//", "xx", ".."])
```

A list that is too short:

```{.python .error}
plot.groups(colors=["black"])
```

## `title`

{{method title}}

**Examples**

Each text is a line:

```python
plot.title("Figure 1", "Survival of women and men")
```

Larger letters that are not bold:

```python
plot.title("Survival of women and men", fontsize=12, bold=False)
```

## `add_footnote`

{{method add_footnote}}

**Examples**

Below the notes that the figure writes by itself:

```python
plot.add_footnote("Source: North Central Cancer Treatment Group.")
```

A dictionary explains abbreviations. They stand in one line:

```python
plot.add_footnote({"CI": "confidence interval"})
```

Without any notes. `plot.notes` still has them:

```python
plot.add_footnote(visible=False)
```

## `panel_labels`

{{method panel_labels}}

**Examples**

Blue labels that are not bold:

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", panels="ecog"
).panel_labels(color="#1D4E9E", bold=False)
```

### Left, center or right

`align="center"` is the default. The label stands above the middle of its panel.
`align="left"` starts it at the left edge, which is the default of
`.theme("journal")`. `align="right"` ends it at the right edge:

```python
ts.plot.histogram(lung, "age", panels="sex").panel_labels(align="left")
```

## `add_stats`

{{method add_stats}}

**Examples**

Which results, in this order. Those of `.add_comparison()` always stay:

```python
plot.add_stats("hazard ratio", "p-value")
```

With your own label, in a corner of the plot:

```python
plot.add_stats({"events": "Deaths / N"}, "median", loc="upper right")
```

With a border around it:

```python
plot.add_stats("events", "median", loc="upper right", border=True)
```

A second call adds to the first:

```python
plot.add_stats("median").add_stats("p-value")
```

Only the names of the groups:

```python
plot.add_stats(visible=False)
```

A result that needs a comparison:

```{.python .error}
ts.plot.survival(lung, time="days", event={"died": 1}).add_stats("p-value")
```

## `axis_table`

{{method axis_table}}

**Examples**

Three numbers for each group, once a year:

```python
plot.axis_table("at risk", "events", "censored", at=[0, 12, 24])
```

Your own label:

```python
plot.axis_table({"at risk": "Patients still followed"})
```

Several statistics below a box plot, each number right below its box:

```python
liver = pd.read_csv("data/liver.csv")
box = ts.plot.boxplot(liver, "albumin", x="stage", by="treatment")
box.axis_table("n", "mean", "sd", "median", beside=True)
```

In a horizontal figure they are columns at the right:

```python
ts.plot.boxplot(
    liver, "albumin", x="stage", by="treatment", horizontal=True
).axis_table("n", "mean (sd)")
```

P-values below each place, after [`.add_comparison()`](put-something-in.md#add_comparison), here with your
own label:

```python
compared = box.add_comparison("p-value", reference="Placebo")
compared.axis_table("n", {"p-value": "p-value, drug against placebo"})
```

No numbers below the axis:

```python
plot.axis_table(visible=False)
```

## `text_columns`

{{method text_columns}}

**Examples**

The columns beside a forest plot:

```python
results = pd.DataFrame(
    {
        "group": ["All patients", "Women", "Men"],
        "ratio": [0.59, 0.52, 0.66],
        "low": [0.42, 0.31, 0.43],
        "high": [0.82, 0.86, 1.02],
        "patients": [228, 90, 138],
    }
)
forest = ts.plot.forest(
    results,
    label="group",
    estimate="ratio",
    conf_low="low",
    conf_high="high",
    columns="patients",
    measure="Hazard ratio",
)
forest
```

The order of the columns, and your own label:

```python
forest.text_columns({"estimate": "HR (95% CI)"}, "patients")
```

The estimate to the left of the plot:

```python
forest.text_columns("estimate", loc="left")
```

## `data_labels`

{{method data_labels}}

**Examples**

The number and the percent at each bar. The bars keep their length, and the texts are printed as in
the tables:

```python
trial = pd.read_csv("data/adsl.csv")
sex = ts.plot.bars(trial, "SEX", id="USUBJID", by="TRT01P")
sex.data_labels("n (%)")
```

`"n"`, `"percent"` and `"n (%)"` work in `bars`, `butterfly`, `dots`, `hys_law`, `sankey`, `sunburst`,
`upset`, `venn` and in a `heatmap` of percents. A note says what 100% is where the figure does not
show it.

`format=` rounds the percent as the tables do, half up, so 12.5 becomes 13:

```python
sex.data_labels("n (%)", format=".0f")
```

In a waterfall plot and in a heat map of means, a number is a value. There `format=` rounds the
value, `.data_labels(format=".1f")`, and the words for counts are an error:

```{.python .error}
trial["CHANGE"] = trial["WEIGHTBL"] - 75
ts.plot.waterfall(trial, "CHANGE", id="USUBJID").data_labels("n (%)")
```

The look of the texts, in any figure:

```python
flow = ts.plot.flow(trial, id="USUBJID", by="TRT01P")
flow.data_labels(color="#1D4E9E")
```

## `replace_text`

{{method replace_text}}

**Examples**

Any text of the figure, by the text that stands there:

```python
plot.replace_text({"Number at risk": "Patients at risk", "Censored": "Lost to follow-up"})
```

A text that is not in the figure:

```{.python .error}
plot.replace_text({"Number at risc": "Patients at risk"})
```

## `formats`

{{method formats}}

**Example**

A decimal comma, in the legend and on the axes:

```python
plot.formats(decimal_mark=",")
```
