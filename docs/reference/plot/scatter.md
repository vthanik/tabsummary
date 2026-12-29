{{signature}}

## See also

| | |
|---|---|
| [`plot.bland_altman`](bland_altman.md) | Do two methods measure the same? |
| [`plot.heatmap`](heatmap.md) | The correlations of many columns |
| [`model`](../model.md) | A regression as a table |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Two numbers against each other](../../guide/figures/two-numbers.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars. Each row is one point, usually one person.

`x`
:   The column with the numbers across, from left to right. Usually it is what comes first or
    explains the other one, such as the weight of the mother.

`y`
:   The column with the numbers that go up. Usually it is the result, such as the weight of the
    child. A row without `x` or without `y` is left out, and a note counts it.

`line`
:   Draws a line through the points, one for each group.

    - `False`: no line.
    - `True` or `"straight"`: the straight line that lies closest to the points (least squares). The
      band shows how exact this line is. It does not say where new points will lie. A note gives the
      slope: how much `y` changes if `x` grows by 1.
    - `"smooth"`: a line that follows the points and can bend (LOESS). It has no band. Use it to see
      if a straight line would be right at all.

    A line needs 3 points or more.

`correlation`
:   One number for how strongly both columns go together, from -1 to 1. It stands in a note, in the
    legend, or above each small figure.

    - `"pearson"` or `True`: how close the points are to a straight line. One extreme value can
      change it a lot.
    - `"spearman"`: the same with the ranks (1st, 2nd, 3rd). Take it if the points follow a bent
      line, or if there are extreme values.
    - `"kendall"`: compares all pairs of people. Good for few people and many equal values. Its
      numbers are usually closer to 0.
    - `False`: no correlation.

    A strong correlation does not say that one thing causes the other.

`confidence`
:   How sure the intervals are, as a number between 0 and 1. It counts for the band of the line, for
    the slope and for the correlation. `0.90` gives shorter intervals and a narrower band.

`legend_numbers`
:   What stands beside the names in the legend.

    - `True`: everything that is known. This is what you get.
    - A word, or a list in your order: `legend_numbers=["n", "r"]`. The words are `"n"` (how many
      points), `"r"` (the correlation) and `"slope"` (the slope of the line).
    - A text with your digits: `"{r:.2f} ({low:.2f}, {high:.2f})"`.
    - A dictionary with your own headings. The value is a word or such a text.
    - `False`: only the names.

## Examples

`births` has one row for each of 189 births. `liver` has one row for each patient of a trial in a
liver disease.

```python
import pandas as pd
import tabular_summary as ts

births = pd.read_csv("data/births.csv")
births["mother_kg"] = births["mother_weight"] * 0.4536
liver = pd.read_csv("data/liver.csv")
```

### Two columns

`x=` goes across and `y=` goes up. You can leave out these two words, as the next examples do. The
note below the figure gives the correlation: 1 means that all points lie on a rising line, 0 that
there is no line.

```python
names = {"mother_kg": "Weight of the mother (kg)", "birth_weight": "Birth weight (g)"}
ts.plot.scatter(births, x="mother_kg", y="birth_weight", labels=names)
```

### `by=`: groups

Each group has its color and its symbol, and its own correlation:

```python
names["smokes"] = "Smokes"
smokers = {"smokes": {"No": "no", "Yes": "yes"}}
ts.plot.scatter(
    births, "mother_kg", "birth_weight", by="smokes", levels=smokers, labels=names
)
```

### `line=`: a line through the points

`True` or `"straight"` draws a straight line. The band around it shows how exact the line is.

```python
ts.plot.scatter(births, "mother_kg", "birth_weight", line=True, labels=names)
```

With groups there is one line for each:

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    line="straight",
    levels=smokers,
    labels=names,
)
```

`"smooth"` follows the points. Use it to see if a straight line is right at all.

```python
ts.plot.scatter(births, "mother_kg", "birth_weight", line="smooth", labels=names)
```

### `correlation=`: how it is calculated

`"pearson"` is what you get if you write nothing. `"spearman"` takes the ranks (first, second,
third) and not the values, so a few very high values do not matter:

```python
units = {"bilirubin": "Bilirubin (mg/dL)", "copper": "Copper in the urine (ug a day)"}
ts.plot.scatter(liver, "bilirubin", "copper", correlation="spearman", labels=units)
```

`"kendall"` compares each pair of patients:

```python
ts.plot.scatter(liver, "bilirubin", "copper", correlation="kendall", labels=units)
```

`False` leaves it out:

```python
ts.plot.scatter(liver, "bilirubin", "copper", correlation=False, labels=units)
```

### `confidence=`: another interval

It changes the band and the interval of the correlation.

```python
ts.plot.scatter(
    births, "mother_kg", "birth_weight", line=True, confidence=0.99, labels=names
)
```

### `x_axis=` and `y_axis=`: log axes

Most patients have low values. On log axes they no longer lie in one corner. The line and the
correlation then use the logarithms too.

```python
ts.plot.scatter(
    liver,
    "bilirubin",
    "copper",
    line=True,
    x_axis={"scale": "log"},
    y_axis={"scale": "log"},
    labels=units,
)
```

### `marks=`: show some people

A mark puts a symbol on the point of a person. Here: who died? A mark needs the column of the
person, `id=`.

```python
ts.plot.scatter(
    liver,
    "bilirubin",
    "albumin",
    id="patient",
    marks={
        "Died": {"where": {"outcome": "died"}, "symbol": "cross", "color": "#a84300"}
    },
    x_axis={"scale": "log"},
    labels={"bilirubin": "Bilirubin (mg/dL)", "albumin": "Albumin (g/dL)"},
)
```

### `x_lines=` and `y_lines=`: lines with a text

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    x_lines={45: "45 kg"},
    y_lines={2500: "Low birth weight"},
    labels=names,
)
```

### `symbols=` and `line_types=`: the look of each group

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    line=True,
    levels=smokers,
    symbols={"No": "circle", "Yes": "triangle"},
    line_types={"No": "solid", "Yes": "dashed"},
    labels=names,
)
```

### `panels=`: a small figure for each value

```python
ts.plot.scatter(
    births, "mother_kg", "birth_weight", panels="race", line=True, labels=names
)
```

### `legend_numbers=`: what stands beside the names

`"r"` is the correlation, `"slope"` the slope of the line, `"n"` the number of points. Each can have
its own heading and digits:

```python
ts.plot.scatter(
    births,
    "mother_kg",
    "birth_weight",
    by="smokes",
    legend_numbers={
        "n": "n",
        "r (95% CI)": "{r:.2f} ({low:.2f}, {high:.2f})",
    },
    labels=names,
)
```

### When something is wrong

A log axis has no place for 0 or for a value below 0. Weight loss has both:

```{.python .error}
lung = pd.read_csv("data/lung.csv")
ts.plot.scatter(lung, "age", "weight_loss", y_axis={"scale": "log"})
```

Two columns are needed:

```{.python .error}
ts.plot.scatter(births, "mother_kg")
```
