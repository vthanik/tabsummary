# The whole figure

Font, size and file, and the look that all figures of a study share. The examples change these curves of
228 patients with lung cancer:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
plot = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", show_in="months"
)
plot
```

## `font`

{{method font}}

**Example**

```python
plot.font("Arial", "Liberation Sans", fontsize=10)
```

## `layout`

{{method layout}}

**Examples**

One column of a journal:

```python
plot.layout(width="89mm", height="80mm")
```

Two panels beside each other:

```python
ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", panels="ecog"
).layout(columns=2, height="auto")
```

A size without room for its parts is an error when the figure is drawn. It names the size that is needed:

```{.python .error}
plot.layout(width=1)
```

## `theme`

{{method theme}}

**Examples**

Write the look of your company or study once. `ts.plot.Theme()` takes the methods for the font, the axes, the grid, the legend, the texts around the data and the groups:

```python
STUDY = (
    ts.plot.Theme()
    .font(fontsize=8)
    .border(linewidth=0.7)
    .grid(visible=False)
    .group("Men", color="gray")
)
plot.theme(STUDY)
```

What the figure itself says lies on top:

```python
plot.theme(STUDY).group("Men", color="#1D4E9E")
```

A list for all groups. A figure with fewer groups takes the first values, and a group without a value keeps its look:

```python
plot.theme(ts.plot.Theme().groups(colors=["black", "gray", "firebrick"]))
```

The list follows the order of the groups, and this can differ from figure to figure. For a report,
`.group("Men", color="gray")` is safer: the color stays with the name.

For all figures of a study, give it once to the subjects:

```python
adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A").plot_theme(STUDY)
safety.plot.boxplot(y="AGE")
```

A theme is the look of figures. For the look of tables and pages, use
[`.style()`](https://vthanik.github.io/tabreport/reference/style.html) of `tabreport`.

## `customize`

{{method customize}}

**Examples**

Only for what no method can do. `figure` and `axes` belong to matplotlib:

```python
def arrow(figure, axes):
    axes.annotate(
        "Half of the men", (9.3, 50), (14, 75), arrowprops={"arrowstyle": "->"}
    )


plot.customize(arrow)
```

## `save`

{{method save}}

**Examples**

PDF and SVG stay sharp at every size:

```python
plot.save("curves.pdf")
plot.save("curves.svg")
```

A PNG file with the resolution that a journal asks for:

```python
plot.save("curves.png", dpi=600)
```

In a report with a title and a page number, as PDF, Word and RTF:

```python
import tabreport as tr

report = tr.figure(plot).title("Figure 1", "Overall survival")
report.save("figure-1.pdf", "figure-1.docx", "figure-1.rtf")
```

An unknown format:

```{.python .error}
plot.save("curves.bmp")
```

## `show`

{{method show}}

**Examples**

Which method changes what? Point at a part:

```python
plot.show(names=True)
```
