---
description: Pictures of all line styles, symbols and patterns of a figure, with the word for each one and its name in SAS.
---

# Line styles, symbols and patterns

Every picture on this page is drawn by the program above it. The name beside a line or a symbol is the word to write.

## Line styles

```python
import tabsummary as ts

styles = ["solid", "dashed", "dotted", "dashdot", (8, 2), (8, 2, 2, 2)]
plot = ts.plot.Figure().layout(width=4.5, height=2.4).font(fontsize=9)
for row, style in enumerate(styles):
    plot = plot.add_line(
        x=[0, 3], y=[-row, -row], linestyle=style, linewidth=2, color="black"
    )
    plot = plot.add_text(str(style), x=3.2, y=-row, align="left")
plot.x_axis(visible=False, limits=(0, 4.2)).y_axis(visible=False).grid(visible=False)
```

Your own style is a list of lengths: a line, a gap, and so on. They are multiples of the line width, so `(8, 2)` with
`linewidth=2` gives lines of 16 points and gaps of 4 points.

Write the word in the method of the part:

```python
import pandas as pd

lung = pd.read_csv("data/lung.csv")
curves = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", show_in="months"
)
curves.lines(group="Women", linestyle="dashed").add_refline(x=12, linestyle=(8, 2), color="gray")
```

`linewidth=0` draws no line.

## Symbols

```python
names = ["circle", "square", "triangle", "triangle down", "diamond", "star", "plus", "cross", "x", "line"]
symbols = ts.plot.Figure().layout(width=4.5, height=3.4).font(fontsize=9)
for row, name in enumerate(names):
    symbols = symbols.add_points(x=[0], y=[-row], marker=name, markersize=9, color="#1D4E9E")
    symbols = symbols.add_text(name, x=0.4, y=-row, align="left")
    if name not in ("x", "line"):
        symbols = symbols.add_points(x=[3], y=[-row], marker=f"open {name}", markersize=9, color="#1D4E9E")
        symbols = symbols.add_text(f"open {name}", x=3.4, y=-row, align="left")
symbols.x_axis(visible=False, limits=(-0.3, 6)).y_axis(visible=False).grid(visible=False)
```

`"x"` and `"line"` are strokes. They have no inside, so there is no open one. At the end of a bar, there is also
`"arrow"`.

```python
curves.censored(marker="open circle", markersize=5)
```

`marker="none"` leaves the symbols out.

## Patterns

A pattern keeps groups apart in a print without colors:

```python
patterns = ["/", "//", "////", "\\\\", "xx", "..", "--", "||", "++", "oo", "**"]
bars = ts.plot.Figure().layout(width=6, height=2.2).font(fontsize=9)
for place, pattern in enumerate(patterns):
    bars = bars.add_bars(x=[place], y=[1], hatch=pattern, color="#CFE0F3")
    bars = bars.add_text(pattern, x=place, y=1.12)
bars.x_axis(visible=False).y_axis(visible=False, limits=(0, 1.2)).grid(visible=False)
```

Repeat a sign to put its lines closer together. In Python, a backslash in a text is written twice.

```python
births = pd.read_csv("data/births.csv")
weights = ts.plot.boxplot(births, "birth_weight", by="smokes", id="mother")
weights.group("yes", color="white", hatch="//")
```

All groups at once, in the order of the legend:

```python
weights.groups(colors=["white", "lightgray"], hatches=["", "//"])
```

## Outlines

`edgecolor=` is the color of the outline of bars, boxes, areas and cells. The pattern keeps its own color:

```python
weights.boxes(edgecolor="black", linewidth=1.2).group("yes", edgecolor="firebrick", hatch="//")
```

A white or very light area has a dark outline by itself, so that you can see it on white paper. `edgecolor="none"`
removes the outline.

## If you know SAS

| In SAS | Here |
|---|---|
| `LINEATTRS=(PATTERN=Solid)` | `linestyle="solid"` |
| `PATTERN=ShortDash`, `MediumDash`, `Dash` | `linestyle="dashed"` |
| `PATTERN=LongDash` | `linestyle=(8, 2)` |
| `PATTERN=Dot`, `ThinDot` | `linestyle="dotted"` |
| `PATTERN=ShortDashDot`, `MediumDashShortDash` | `linestyle="dashdot"` |
| `LINEATTRS=(THICKNESS=2)` | `linewidth=2` |
| `OUTLINEATTRS=(COLOR=Black)` | `edgecolor="black"` |
| `STYLEATTRS DATACOLORS=(black gray)` | `.groups(colors=["black", "gray"])` |
| `STYLEATTRS DATALINEPATTERNS=`, `DATASYMBOLS=` | `.groups(linestyles=[...])`, `.groups(markers=[...])` |
| `NOOUTLINE` | `edgecolor="none"` |
| `MARKERATTRS=(SYMBOL=CircleFilled)` | `marker="circle"` |
| `SYMBOL=Circle` | `marker="open circle"` |
| `SYMBOL=TriangleDownFilled` | `marker="triangle down"` |
| `SYMBOL=X` | `marker="x"` |
| `SYMBOL=Plus` | `marker="+"` |
| `MARKERATTRS=(SIZE=8)` | `markersize=8` |
| `FILLPATTERNATTRS=(PATTERN=X1)`, `L1` or `R1` | `hatch="xx"`, `"//"` or `"\\\\"` |
| `TRANSPARENCY=0.7` | `alpha=0.3`, the other way round: 1 is solid |

`SYMBOL=Plus` is a thin plus, `"+"`. The word `"plus"` is a thick one that can be open.
