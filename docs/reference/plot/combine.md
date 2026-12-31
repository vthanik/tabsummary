{{signature}}

## See also

| | |
|---|---|
| [Several figures in one](../../guide/figures/combine.md) | User guide |
| [`panels=`](index.md#panels-one-panel-for-each-value) | The same figure once for each value of a column |
| [Figures on a page](../../guide/files.md#figures) | Titles and footnotes in PDF, Word and RTF |

## Parameters

`figures`
:   A list of rows, and each row is a list of figures. Each one comes from a function of `ts.plot`, or from
    `table.plot()`.

    - `[[a, b], [c]]` puts `a` and `b` beside each other and `c` below them, over the full width.
    - `[a, b]` is one row. `[[a], [b]]` is one column.

    The axes of a row stand at the same height. A note that is the same in all figures is printed once.

    If all figures would show the same legend, there is one for all of them, at the bottom.

`letters`
:   `True` writes A, B, C at the upper left of the figures. A note that belongs to only some of them then begins
    with their letters, `A, C:`. Default: `False`.

`widths`
:   How wide the figures of a row are, compared with each other: `widths=[2, 1]` makes the first one twice as
    wide. A row with another number of figures has equal widths. Default: equal widths.

## Returns

A combined figure with these members:

| | |
|---|---|
| `.save("figure.pdf")` | Saves it as PDF, PNG, SVG, TIFF or HTML. `dpi=600` sets the resolution of a PNG or TIFF |
| `.layout(width="183mm", height="auto")` | Sets the size of the whole figure. Default: 7.2 inches wide, or more if the figures need it |
| `.notes` | The notes below the figure |

A size that you gave to one of the figures with its own `.layout()` is not used here.

## Examples

`births` has one row for each of 189 births, and `chicks` one row for each weighing of a chick.

```python
import pandas as pd
import tabsummary as ts

births = pd.read_csv("data/births.csv")
chicks = pd.read_csv("data/chicks.csv")
growth = ts.plot.means(
    chicks, "weight", x="day", by="diet", id="chick", labels={"weight": "Weight (g)"}
)
spread = ts.plot.boxplot(births, "birth_weight", by="smokes")
points = ts.plot.scatter(births, x="mother_weight", y="birth_weight")
```

### `figures`: rows of figures

```python
ts.plot.combine([[spread, points], [growth]])
```

### `letters=`: A, B, C

```python
ts.plot.combine([[spread, points]], letters=True)
```

Small letters, as some journals ask for:

```python
ts.plot.combine([[spread, points]], letters="a")
```

### `widths=`: one figure wider than the other

```python
ts.plot.combine([growth, spread], widths=[2, 1])
```

### The size

```python
ts.plot.combine([[spread], [points]], letters=True).layout(width="89mm")
```

### Errors

A table is not a figure. `table.plot()` gives its figure, if it has one:

```{.python .error}
table = ts.summary(births, ["mother_weight"], by="smokes")
ts.plot.combine([spread, table])
```

Three figures beside each other need more room than this. The message says how much:

```{.python .error}
ts.plot.combine([growth, spread, points]).layout(width=3).save("figure.pdf")
```
