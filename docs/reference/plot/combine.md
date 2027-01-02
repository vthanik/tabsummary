{{signature}}

## See also

| | |
|---|---|
| [Several figures in one](../../guide/figures/combine.md) | User guide |
| [`panels=`](index.md#panels-one-panel-for-each-value) | The same figure once for each value of a variable |
| [Figures on a page](../../guide/files.md#figures) | Titles and footnotes in PDF, Word, RTF and Excel |

## Parameters

`figures`
:   A list of rows, and each row is a list of figures. Each one comes from a function of `ts.plot`, or from
    the same function of a population, such as `study.plot.means(...)`.

    - `[[a, b], [c]]` puts `a` and `b` beside each other and `c` below them, over the full width.
    - `[a, b]` is one row. `[[a], [b]]` is one column.

    The axes of a row stand at the same height. A note that is the same in all figures is printed once.

    If all figures would show the same legend, there is one for all of them, at the bottom.

`letters`
:   `True` writes A, B, C at the upper left of the figures, and `letters="a"` writes a, b, c. A note that belongs
    to only some of them then begins with their letters, `A, C:`. Default: `False`.

    Use letters if the figures leave out different subjects. Otherwise two notes with different numbers stand below
    each other, and nothing says which figure each one is about.

`width_ratios`
:   How wide the figures of a row are, compared with each other: `width_ratios=[2, 1]` makes the first one twice as
    wide. A row with another number of figures has equal widths. Default: equal widths.

`height_ratios`
:   The same for the rows: `height_ratios=[2, 1]` makes the first row twice as high as the second. Default: each row is as
    high as its figures need.

    The whole figure stays as high as it was. `.layout(height=)` changes that. If a row has too little room for its
    texts, the figure becomes higher.

## Returns

A combined figure with these members:

| | |
|---|---|
| `.save("figure.pdf")` | Saves it as PDF, PNG, SVG, TIFF, EPS or HTML. `dpi=600` sets the resolution of a PNG or TIFF |
| `.title("Figure 1", "Weight")` | Writes a title for the whole, with the parameters of [`.title()`](../figure/legend-and-texts.md#title) of a figure |
| `.theme("journal")` | Gives all figures one [theme](../figure/the-whole-figure.md#theme) |
| `.font("Arial", fontsize=8)` | Sets the [font](../figure/the-whole-figure.md#font) of all texts |
| `.layout(width="183mm", height="auto")` | Sets the size of the whole figure. Default: 7.2 inches wide, or more if the figures need it |
| `.notes` | The notes below the figure |

What a single figure says itself lies on top of `.theme()` and `.font()`: a figure with its own `.theme()` keeps it, and so
does one with its own `.font()`. The title, the letters and the notes of the whole always have the look of the whole.

The title of a single figure stays above it. All other changes, such as an axis, belong to the single figure, before you
combine them.

The size that one of the figures has from its own `.layout(width=, height=)` is not used here, and a warning says so.
Write `width_ratios=` and `height_ratios=`, and `.layout()` of the combined figure.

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

### `figures=`: rows of figures

Two figures beside each other, and one below them. `figures` is the first parameter, so its name can be left
out, as in the next examples:

```python
ts.plot.combine(figures=[[spread, points], [growth]])
```

### `letters=`: A, B, C

```python
ts.plot.combine([[spread, points]], letters=True)
```

Small letters, as some journals ask for:

```python
ts.plot.combine([[spread, points]], letters="a")
```

### `width_ratios=`: one figure wider than the other

```python
ts.plot.combine([growth, spread], width_ratios=[2, 1])
```

### `height_ratios=`: one row higher than the other

```python
ts.plot.combine([[growth], [spread]], height_ratios=[2, 1]).layout(height=6)
```

### `.title()`: a title for the whole

```python
ts.plot.combine([[spread, points]], letters=True).title("Figure 1", "Weight at birth")
```

### `.theme()` and `.font()`: one look for all figures

With `"journal"`, the title stands below the figures on one line:

```python
both = ts.plot.combine([[spread, points]], letters=True)
both.title("Figure 1", "Weight at birth").theme("journal").font(fontsize=8)
```

### The size

```python
ts.plot.combine([[spread], [points]], letters=True).layout(width="89mm")
```

### Errors

A table is not a figure. The message says how a table with comparisons or a model becomes one:

```{.python .error}
table = ts.table(births, id="mother", columns="smokes").add_summary("mother_weight")
ts.plot.combine([spread, table])
```

`height_ratios` has one number for each row, and here are two rows:

```{.python .error}
ts.plot.combine([[growth], [spread]], height_ratios=[2, 1, 1])
```

Three figures beside each other need more room than this. The message says how much:

```{.python .error}
ts.plot.combine([growth, spread, points]).layout(width=3).save("figure.pdf")
```
