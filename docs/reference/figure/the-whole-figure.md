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

The look of a journal, with Times New Roman. `"clinical"` is the default:

```python
plot.theme("journal")
```

What the figure itself says lies on top, wherever `.theme()` stands:

```python
plot.theme("journal").font(fontsize=10)
```

A theme of your own comes from `tabreport`, so tables and figures of a report share it. A figure takes its
font and the look of its title and footnotes:

```python
import tabreport as tr

ours = tr.Theme("journal").font("Arial", fontsize=8)
plot.theme(ours)
```

For all figures of a study, give the theme once to the subjects:

```python
adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A").plot_theme("journal")
safety.plot.boxplot(y="AGE")
```

A name that is no theme:

```{.python .error}
plot.theme("medical")
```

## `precision`

{{method precision}}

**Example**

Four decimals, for a trial with a significance level of 0.025. The table beside the figure takes the same step:

```python
plot.add_comparison("p-value").precision(p=".4f")
```

A number of decimals is no format:

```{.python .error}
plot.precision(p=4)
```

## `pipe`

{{method pipe}}

**Example**

Write the steps that all figures of your study share once, as a function:

```python
def our_look(plot):
    return (
        plot.font(fontsize=8)
        .borders(linewidth=0.7)
        .grid(visible=False)
        .group("Men", color="gray")
    )


plot.pipe(our_look)
```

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
plot.save("curves.pdf", "curves.svg")
```

A PNG file with the resolution that a journal asks for:

```python
plot.save("curves.png", dpi=600)
```

On a page with a title, as PDF, Word, RTF and Excel. `tr.Report` takes the figure:

```python
import tabreport as tr

tr.Report(plot).title("Figure 1", "Overall survival").save(
    "figure-1.pdf", "figure-1.docx", "figure-1.rtf", "figure-1.xlsx"
)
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
