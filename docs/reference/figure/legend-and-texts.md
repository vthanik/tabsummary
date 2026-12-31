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
    compare="Men",
    time_unit="days",
    show_in="months",
)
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
plot.stats(visible=False).legend("top", title="Sex")
```

```python
plot.stats(visible=False).legend("top", title="Sex", ncols=1)
```

With a line around it, here or outside the plot:

```python
plot.stats(visible=False).legend("upper right", border=True)
```

The name of each group at its line:

```python
plot.stats(visible=False).legend("lines")
```

At a place of your own, from `(0, 0)` at the lower left to `(1, 1)`:

```python
plot.legend((0.45, 0.8))
```

Without a legend. The results stay, in a corner:

```python
plot.stats(loc="upper right").legend(visible=False)
```

## `color_bar`

{{method color_bar}}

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
cells.color_bar("right", label="r", fontsize=9)
```

Other limits, so that small correlations differ more. A note says how many cells are beyond them:

```python
cells.color_bar(limits=(-0.6, 0.6))
```

Its numbers, and your own colors:

```python
cells.color_bar(ticks="every 0.25", colors=["#5E3C99", "white", "#E66101"])
```

Without it, the numbers in the cells are enough:

```python
cells.color_bar(visible=False)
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

## `title`

{{method title}}

**Example**

```python
plot.title("Survival of women and men", fontsize=12)
```

## `footnote`

{{method footnote}}

**Examples**

Below the notes that the figure writes by itself:

```python
plot.footnote("Source: North Central Cancer Treatment Group.")
```

Without any notes. `plot.notes` still has them:

```python
plot.footnote(visible=False)
```

## `panel_headings`

{{method panel_headings}}

**Example**

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", panels="ecog"
).panel_headings(color="#1D4E9E", fontweight="normal")
```

## `stats`

{{method stats}}

**Examples**

Which results, in this order:

```python
plot.stats("hazard ratio", "p")
```

With your own heading, in a corner of the plot:

```python
plot.stats({"events": "Deaths / N"}, "median", loc="upper right")
```

Only the names of the groups:

```python
plot.stats(visible=False)
```

A result that needs a comparison:

```{.python .error}
ts.plot.survival(lung, time="days", event={"died": 1}).stats("p")
```

## `axis_table`

{{method axis_table}}

**Examples**

Three numbers for each group, once a year:

```python
plot.axis_table("at risk", "events", "censored", at=[0, 12, 24])
```

Your own heading:

```python
plot.axis_table({"at risk": "Patients still followed"})
```

Several statistics below a box plot, each number right below its box:

```python
liver = pd.read_csv("data/liver.csv")
box = ts.plot.boxplot(liver, "albumin", x="stage", by="treatment")
box.axis_table("n", "mean", "sd", "median", beside=True)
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
    low="low",
    high="high",
    columns="patients",
    measure="Hazard ratio",
)
forest
```

The order of the columns, and your own heading:

```python
forest.text_columns({"estimate": "HR (95% CI)"}, "patients")
```

The estimate to the left of the plot:

```python
forest.text_columns("estimate", loc="left")
```

## `data_labels`

{{method data_labels}}

**Example**

```python
trial = pd.read_csv("data/adsl.csv")
flow = ts.plot.flow(trial, by="TRT01P")
flow.data_labels(color="#1D4E9E")
```

## `texts`

{{method texts}}

**Examples**

Any text of the figure, by the text that stands there:

```python
plot.texts({"Number at risk": "Patients at risk", "Censored": "Lost to follow-up"})
```

A decimal comma, in the legend and on the axes:

```python
plot.texts(decimal_mark=",")
```

A text that is not in the figure:

```{.python .error}
plot.texts({"Number at risc": "Patients at risk"})
```
