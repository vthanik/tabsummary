{{signature}}

## See also

| | |
|---|---|
| [`plot.boxplot`](boxplot.md) | Median and spread, shorter, and good for many groups |
| [`plot.ecdf`](ecdf.md) | The percent of people at or below each value |
| [`plot.qq`](qq.md) | Do the values have a normal shape? |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Counts and shapes](../../guide/figures/counts.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each person. If a person has several rows,
    for example one for each visit, choose one with `where={"AVISIT": "Week 24"}`.

`value`
:   The column with the numbers, for example `"birth_weight"`. Empty cells are left out, and a note
    counts them.

`width`
:   How wide each bar is, in the unit of your values: `width=10` puts ages 60 to 69 in one bar. A
    value at the border belongs to the bar at its right.

    - Wide bars show the rough shape and hide details.
    - Narrow bars show details, but also chance: with few people the heights jump up and down.
    - `width=1` for whole numbers gives each number its own bar.

    If you leave it out, the spread of the values and the number of people decide.

`curve`
:   Draws a line over the bars.

    - `"normal"`: the bell shape with the same mean and standard deviation (SD) as your values. Take
      it to see if the values are close to this shape. Many tests expect that.
    - `"kernel"`: a smooth line that follows your values, whatever their shape is. Take it to see
      the shape without the steps of the bars.

    If you leave it out, there is no line. A group with fewer than 2 different values gets none.

`stats`
:   What the height of the bars shows.

    - `"percent"`: percent of the people with a value, for each group. Groups of different size can
      be compared.
    - `"n"`: the number of people.

## Examples

`births` has one row for each of 189 births. `adsl` has one row for each patient of a public CDISC
study.

```python
import pandas as pd
import tabular_summary as ts

births = pd.read_csv("data/births.csv")
adsl = pd.read_csv("data/adsl.csv")
```

### One group

Each bar covers a small part of the values. Its height is the percent of children in this part. You
can leave out `value=`, as the next examples do.

```python
names = {"birth_weight": "Birth weight (g)"}
ts.plot.histogram(births, value="birth_weight", labels=names)
```

### `by=`: the groups below each other

All groups have the same bars and the same axes, so you can compare them.

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AGE": "Age (years)"},
)
safety.plot.histogram("AGE")
```

### `width=`: how wide a bar is

`2` means two years, because the values are years. Narrow bars show more detail, and wide bars show
a calmer shape.

```python
safety.plot.histogram("AGE", width=2)
```

```python
safety.plot.histogram("AGE", width=10)
```

### `curve="normal"`: is the shape normal?

The line is the normal curve with the same mean and SD (the usual distance from the mean). If the
bars follow it, the values have a normal shape.

```python
ts.plot.histogram(
    births,
    "birth_weight",
    width=250,
    curve="normal",
    labels={"birth_weight": "Birth weight (g)"},
)
```

### `curve="kernel"`: a smooth line

This line follows the values and assumes no shape:

```python
ts.plot.histogram(
    births,
    "birth_weight",
    width=250,
    curve="kernel",
    labels={"birth_weight": "Birth weight (g)"},
)
```

### `stats="n"`: numbers and not percents

`"percent"` is what you get if you write nothing. `"n"` counts the patients:

```python
safety.plot.histogram("AGE", width=5, stats="n")
```

### `panels=`: a small figure for each value

With `by=` too, there is a small figure for each pair:

```python
safety.plot.histogram(
    "AGE", width=10, panels="SEX", levels={"SEX": {"Women": "F", "Men": "M"}}
)
```

### `x_lines=`: a line with a text

```python
ts.plot.histogram(
    births,
    "birth_weight",
    width=250,
    x_lines={2500: "Low birth weight"},
    labels={"birth_weight": "Birth weight (g)"},
)
```

### When something is wrong

A name that is not in your data stops, and the message shows the nearest one:

```{.python .error}
ts.plot.histogram(births, "birthweight")
```

`width=` has the unit of the values. Here somebody wrote kilograms, but the data are grams:

```{.python .error}
ts.plot.histogram(births, "birth_weight", width=0.25)
```
