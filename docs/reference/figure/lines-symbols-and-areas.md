# Lines, symbols and areas

What the data themselves look like. `group=` changes one group, `panel=` one panel, or a list of them. To change a
group everywhere, also in the legend, use [`group`](legend-and-texts.md#group). All names of line styles, symbols and
patterns, with pictures: [Line styles, symbols and patterns](../../guide/figures/line-styles.md). The examples change two
figures:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
liver = pd.read_csv("data/liver.csv")
plot = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", display_unit="months"
)
box = ts.plot.boxplot(liver, "albumin", x="stage", by="treatment")
plot
```

## `lines`

{{method lines}}

**Examples**

All lines thinner:

```python
plot.lines(linewidth=1)
```

Only one of them dashed:

```python
plot.lines(group="Women", linestyle="dashed")
```

A visit without values interrupts a line. Here the program leaves out the weights of diet 1 on day 10. `"join"`
draws the line across it:

```python
chicks = pd.read_csv("data/chicks.csv")
chicks = chicks[(chicks["diet"] != "Diet 1") | (chicks["day"] != 10)]
growth = ts.plot.means(
    chicks, "weight", x="day", by="diet", where={"diet": ["Diet 1", "Diet 3"]}
)
growth.lines(missing="join")
```

## `areas`

{{method areas}}

**Examples**

The circles of a Venn diagram are lighter, with a thicker outline:

```python
births = pd.read_csv("data/births.csv")
overlap = ts.plot.venn(births, ["smokes", "low_weight"], id="mother")
overlap.areas(alpha=0.3, linewidth=2)
```

The stacked areas of [`plot.states`](../plot/states.md). In black and white, a pattern separates them:

```python
periods = pd.DataFrame({
    "patient": [1, 1, 2, 2, 3],
    "state": ["On drug", "Stopped", "On drug", "Stopped", "On drug"],
    "from": [0, 4, 0, 9, 0],
    "to": [4, 12, 9, 12, 12],
})
stacked = ts.plot.states(periods, "state", start="from", end="to", id="patient")
stacked.areas(group="Stopped", color="white", hatch="//")
```

## `bands`

{{method bands}}

**Examples**

The confidence interval of each curve:

```python
plot.bands()
```

Only for one group, lighter:

```python
plot.bands(group="Women", alpha=0.1)
```

In place of the error bars of the [means](../plot/means.md):

```python
chicks = pd.read_csv("data/chicks.csv")
weight = ts.plot.means(chicks, "weight", x="day", by="diet")
weight.bands()
```

## `error_bars`

{{method error_bars}}

**Examples**

With several groups, intervals at a few times are easier to read than bands:

```python
plot.error_bars(times=[6, 12, 18, 24])
```

## `censored`

{{method censored}}

**Examples**

Circles instead of plus signs:

```python
plot.censored(marker="open circle", markersize=4)
```

A line around the word "Censored", but not around the legend:

```python
plot.censored(border=True)
```

No marks:

```python
plot.censored(visible=False)
```

## `medians`

{{method medians}}

**Examples**

In curves, the lines that lead to the median time:

```python
plot.medians(color="gray", linestyle="dashed", linewidth=1)
```

Without them:

```python
plot.medians(visible=False)
```

In a box plot, the line in each box:

```python
box.medians(color="firebrick", linewidth=2)
```

## `boxes`

{{method boxes}}

**Examples**

Boxes of one group with a pattern, for printing without colors:

```python
box.boxes(group="Drug", hatch="//")
```

White boxes with a dark outline, and a red one for one group:

```python
box.boxes(color="white").boxes(group="Drug", edgecolor="firebrick", linewidth=1.5)
```

A line without a width has no color:

```{.python .error}
box.boxes(edgecolor="firebrick", linewidth=0)
```

A part that this figure does not have:

```{.python .error}
plot.boxes(color="gray")
```

## `whiskers`

{{method whiskers}}

**Example**

Gray, dashed whiskers:

```python
box.whiskers(color="gray", linestyle="dashed")
```

## `means`

{{method means}}

**Example**

A diamond at the mean of each box. The line in the box is the median:

```python
box.means(marker="diamond", markersize=5)
```

## `outliers`

{{method outliers}}

**Example**

Gray crosses instead of circles:

```python
box.outliers(marker="cross", color="gray")
```

## `points`

{{method points}}

**Examples**

Every value beside its box:

```python
box.points(markersize=2, alpha=0.5)
```

## `fit_lines`

{{method fit_lines}}

**Examples**

The regression line of a [scatter plot](../plot/scatter.md), thinner and black:

```python
labels = {"bilirubin": "Bilirubin (mg/dL)", "copper": "Copper in the urine (ug a day)"}
cloud = ts.plot.scatter(liver, "bilirubin", "copper", log="xy", fit="linear", labels=labels)
cloud.fit_lines(color="black", linewidth=1)
```

Only one group dashed:

```python
arms = ts.plot.scatter(
    liver,
    "bilirubin",
    "copper",
    by="treatment",
    log="xy",
    fit="linear",
    labels=labels,
)
arms.fit_lines(group="Placebo", linestyle="dashed")
```

The figure calculates the line, so ask for it there:

```{.python .error}
ts.plot.scatter(liver, "bilirubin", "copper").fit_lines(color="black")
```

## `bars`

{{method bars}}

**Example**

Lighter bars:

```python
chicks = pd.read_csv("data/chicks.csv")
weights = chicks.groupby(["diet", "day"], as_index=False)["weight"].agg(["mean", "std"])
bars = ts.plot.Figure(weights.query("day in [0, 10, 21]"), x="day", by="diet")
bars = bars.x_axis(label="Day").y_axis(label="Weight (g)")
bars.add_bars(y="mean").bars(alpha=0.6)
```

## `inner_bars`

{{method inner_bars}}

**Example**

The time in response within the time on treatment, in three patients:

```python
treated = pd.DataFrame(
    {"patient": ["A", "B", "C"], "months": [14, 9, 5], "from": [2, 3, 1], "to": [11, 9, 4]}
)
lanes = ts.plot.swimmer(
    treated,
    "months",
    id="patient",
    inner_bars={"start": "from", "end": "to"},
    labels={"patient": "Patient", "months": "Months on treatment", "to": "In response"},
)
lanes.inner_bars(color="firebrick")
```

## `cells`

{{method cells}}

**Examples**

The cells of a [heat map](../plot/heatmap.md) with a wider line between them. Their colors belong to
[`colorbar`](legend-and-texts.md#colorbar):

```python
penguins = pd.read_csv("data/penguins.csv")
cells = ts.plot.heatmap(penguins, ["bill_length", "bill_depth", "body_mass"])
cells.cells(linewidth=3)
```

## `marks`

{{method marks}}

**Examples**

The response at each scan of one patient:

```python
scans = pd.read_csv("data/cancer_adtr.csv")
profile = ts.plot.profile(
    scans,
    "C-005",
    id="USUBJID",
    time_unit="months",
    panels={
        "Tumor size (%)": {"value": "PCHG", "day": "MONTH"},
        "Response": {"day": "MONTH", "color": "AVALC"},
    },
)
profile.marks(marker="diamond", markersize=6)
```

Each event of a [waterfall plot](../plot/waterfall.md) has a symbol. `group` is its name in the legend:

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
few = ts.plot.waterfall(
    cancer,
    "BESTCHG",
    id="USUBJID",
    where={"STAGE": "III", "TRT01P": "New drug"},
    marks={"Died": {"where": {"DTHMONTH": ">0"}}},
)
few.marks(group="Died", marker="x", color="black")
```

## `arrows`

{{method arrows}}

**Example**

Thicker blue arrows in a [flow diagram](../plot/flow.md):

```python
adsl = pd.read_csv("data/adsl.csv")
ts.plot.flow(adsl, id="USUBJID", by="TRT01P").arrows(color="#1D4E9E", linewidth=1.5)
```

The arrows of [`.add_text(arrow_to=)`](put-something-in.md#add_text):

```python
plot.add_text("Year 1", x=16, y=80, arrow_to=(12, 55)).arrows(linewidth=1.5)
```

## `reflines`

{{method reflines}}

**Example**

Two reference lines, both red and dashed:

```python
plot.add_refline(x=12).add_refline(y=50).reflines(
    color="firebrick", linestyle="dashed", linewidth=1.5
)
```

## `shading`

{{method shading}}

**Example**

The first six months in light orange:

```python
plot.add_shading(x=(0, 6)).shading(color="#FCE8D5")
```

## `brackets`

{{method brackets}}

**Example**

A thicker gray bracket:

```python
groups = ts.plot.boxplot(liver, "albumin", by="treatment")
compared = groups.add_comparison("p-value", reference="Placebo")
compared.add_bracket("Placebo", "Drug").brackets(linewidth=1.5, color="gray")
```

## `stripes`

{{method stripes}}

**Example**

A [forest plot](../plot/forest.md) has stripes by itself. Without them:

```python
sexes = pd.DataFrame(
    {
        "group": ["All patients", "Women", "Men"],
        "ratio": [0.59, 0.52, 0.66],
        "low": [0.42, 0.31, 0.43],
        "high": [0.82, 0.86, 1.02],
    }
)
forest = ts.plot.forest(
    sexes, label="group", estimate="ratio", conf_low="low", conf_high="high"
)
forest.stripes(visible=False)
```
