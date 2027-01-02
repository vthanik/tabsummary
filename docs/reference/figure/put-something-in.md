# Put something in

Every method that starts with `add_` puts in something new: a line at a value, a text, or your own numbers.
[`ts.plot.Figure`](../figure.md) starts an empty figure for them. The examples use two figures: `plot`, the
survival of 228 patients with lung cancer, and `own`, the weight of 50 chicks on four diets:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
plot = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", display_unit="months"
)
chicks = pd.read_csv("data/chicks.csv")
weights = chicks.groupby(["diet", "day"], as_index=False)["weight"].agg(
    ["mean", "std", "count"]
)
weights["low"] = weights["mean"] - weights["std"]
weights["high"] = weights["mean"] + weights["std"]
own = ts.plot.Figure(weights, x="day", by="diet")
own = own.x_axis(label="Days since hatching").y_axis(label="Weight (g)")
own.add_line(y="mean")
```

## `add_comparison`

{{method add_comparison}}

**Examples**

The hazard ratio and the p-value of women against men:

```python
plot.add_comparison("hazard ratio (ci)", "p-value", reference="Men")
```

The same comparison within each ECOG score. `strata` is for survival curves. The notes name the variables, and count
the subjects without a value in them:

```python
plot.add_comparison("hazard ratio (ci)", "p-value", reference="Men", strata="ecog")
```

One test of all groups at once needs no `reference`:

```python
plot.add_comparison("p-value")
```

The p-values of a box plot stand below it, one for each group:

```python
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
ages = safety.plot.boxplot("AGE")
ages.add_comparison("p-value", reference="Placebo", tests="t test")
```

`dots` gets a second plot with the difference, here with the method of Miettinen and Nurminen and a 90%
interval:

```python
events = safety.plot.dots(adae, "AEDECOD", at_least="15%")
events.add_comparison(
    "difference (90% miettinen-nurminen ci)",
    reference="Placebo",
    favors=("More with placebo", "More with the drug"),
)
```

A group that does not exist:

```{.python .error}
ages.add_comparison("p-value", reference="placebo")
```

## `add_line`

{{method add_line}}

**Examples**

Lines with a band and a symbol for each group:

```python
two = weights[weights["diet"].isin(["Diet 1", "Diet 3"])]
ts.plot.Figure(two, x="day", by="diet").add_line(
    y="mean", low="low", high="high", marker=True
)
```

From another data frame, on top of a figure. It has no variable with groups, so `by=None`:

```python
goal = pd.DataFrame({"day": [0, 21], "weight": [40, 250]})
own.add_line(y="mean").add_line(
    goal, x="day", y="weight", by=None, label="Goal", color="gray", linestyle="dotted"
)
```

A variable that is not there:

```{.python .error}
own.add_line(chicks, y="weigth")
```

## `add_points`

{{method add_points}}

**Examples**

The mean of each diet and day, with one standard deviation below and above it:

```python
own.add_points(y="mean", low="low", high="high", markersize=4)
```

Each chick as a symbol, behind the means:

```python
own.add_points(chicks, y="weight", markersize=2).add_line(y="mean")
```

Some values of the figure itself, in another color. `where` chooses them, and no variable needs to be named again:

```python
liver = pd.read_csv("data/liver.csv")
box = ts.plot.boxplot(liver, "bilirubin", x="stage", by="treatment")
box.add_points(where={"bilirubin": ">20"}, color="red", label="Above 20 mg/dL")
```

In a figure with `panels=`, a point goes to the panel that its row names. Here the heaviest penguin of each species stands in
the panel of its `species`. The second data frame has no such variable, so its point stands in every panel:

```python
penguins = pd.read_csv("data/penguins.csv")
heavy = penguins.dropna().sort_values("body_mass").groupby("species").tail(1)
mean = pd.DataFrame({"bill_length": [44], "bill_depth": [17]})
ts.plot.scatter(penguins, "bill_length", "bill_depth", panels="species").add_points(
    heavy, x="bill_length", y="bill_depth", color="red", label="Heaviest"
).add_points(
    mean, x="bill_length", y="bill_depth", marker="diamond", label="Mean of all"
)
```

## `add_bars`

{{method add_bars}}

**Example**

Three of the days as bars, with the same intervals:

```python
last = weights.query("day in [0, 10, 21]")
ts.plot.Figure(last, x="day", by="diet").add_bars(y="mean", low="low", high="high")
```

## `add_table`

{{method add_table}}

**Examples**

How many chicks each mean comes from:

```python
own.add_line(y="mean").add_table(text="count", label="Number of chicks")
```

From another data frame, whose variables have other names:

```python
heavy = chicks[chicks["weight"] > 100].groupby(["diet", "day"]).size()
heavy = heavy.reset_index(name="n").rename(columns={"day": "age", "diet": "food"})
own.add_line(y="mean").add_table(
    heavy, text="n", x="age", by="food", label="Chicks above 100 g"
)
```

## `add_refline`

{{method add_refline}}

**Examples**

A line at one year, with a text:

```python
plot.add_refline(x=12, label="Year 1")
```

With its own color, style and thickness:

```python
plot.add_refline(x=12, label="Year 1", color="firebrick", linestyle="dotted", linewidth=2)
```

A line at each of several values. A list needs only one call:

```python
plot.add_refline(x=[6, 12, 24], color="lightgray")
```

Two lines, each with its own look:

```python
(
    plot.add_refline(x=12, label="Year 1", linestyle="solid")
    .add_refline(y=25, label="25%", color="seagreen", linestyle="dashdot")
)
```

To change all of them at once, write [`.reflines()`](lines-symbols-and-areas.md#reflines). The dotted lines to the
medians of survival curves have a method of their own: [`.medians()`](lines-symbols-and-areas.md#medians).

## `add_shading`

{{method add_shading}}

**Examples**

The first six months, with a text at the top:

```python
plot.add_shading(x=(0, 6), label="Treatment")
```

A range of the y axis:

```python
plot.add_shading(y=(40, 60), alpha=0.5)
```

## `add_text`

{{method add_text}}

**Examples**

At a place of the data:

```python
plot.add_text("Last patient\nstill followed", x=33.5, y=20, align="right")
```

In a corner of the plot, with a border. The words are those of
[`.legend()`](legend-and-texts.md#legend), and `loc=(0.5, 0.9)` is a place between the corners:

```python
plot.add_text("Data of a published trial", loc="upper right", border=True)
```

An arrow from the text to a point:

```python
plot.add_text("Half of the women\nare still alive", x=20, y=75, arrow_to=(14, 50))
```

`arrow_to` takes what the axes show: numbers, dates, visits and the names of rows. `loc` and `arrow_to` go together
too. `color` changes the text and its arrow, and
[`.arrows(linewidth=1.5)`](lines-symbols-and-areas.md#arrows) changes all arrows. If the point lies outside the axes,
the text stays, the arrow is left out, and a note says so.

If the figure has several panels, a text in a corner stands in each of them. `panel="..."` chooses one.

A hazard ratio or a p-value does not need to be typed. [`.add_stats()`](legend-and-texts.md#add_stats) prints the calculated
one, which stays right when the data change:

```python
compared = ts.plot.survival(
    lung,
    time="days",
    event={"died": 1},
    by="sex",
    time_unit="days",
    display_unit="months",
).add_comparison("hazard ratio (ci)", "p-value", reference="Men")
compared.add_stats("hazard ratio", "p-value", loc="upper right", border=True)
```

A place outside the plot:

```{.python .error}
plot.add_text("Data of a published trial", loc="bottom")
```

## `add_bracket`

{{method add_bracket}}

**Examples**

The p-value of stage 4 above its two boxes:

```python
liver = pd.read_csv("data/liver.csv")
stages = ts.plot.boxplot(liver, "albumin", x="stage", by="treatment")
compared = stages.add_comparison("p-value", reference="Placebo")
compared.add_bracket("Placebo", "Drug", x=4)
```

Without names, each comparison that was made gets its bracket:

```python
compared.add_bracket()
```

The same after a bracket with its own look: the others are added, and none stands twice:

```python
compared.add_bracket("Placebo", "Drug", x=4, color="firebrick").add_bracket()
```

In a horizontal figure the brackets stand at the right, and the place is `y`:

```python
lying = ts.plot.boxplot(liver, "albumin", x="stage", by="treatment", horizontal=True)
lying.add_comparison("p-value", reference="Placebo").add_bracket("Placebo", "Drug", y=4)
```

Your own text:

```python
one = ts.plot.boxplot(liver, "albumin", by="treatment")
one.add_bracket("Placebo", "Drug", text="n.s.")
```
