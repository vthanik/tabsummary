---
description: The names of all areas and parts of a figure, with the method that changes each one.
hide:
  - toc
---

# The layout of a figure

Every area and every part of a figure has a name. Point at one to see what it is and how to change it. Click to keep it, then copy the line.

With the keyboard, Tab goes from part to part, Enter goes to the line, and Escape goes back.

{{graph_layout}}

## Change a part

The name of a part is the name of its method. Write it after the figure:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
plot = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", display_unit="months"
)
plot = plot.legend("upper right").lines(linewidth=2).x_axis(ticks="every 6")
plot
```

Write `plot = ` in front, because a method gives a new figure and leaves the old one as it was.

## See the names on your own figure

`show(names=True)` puts the names beside your figure. In a notebook and in a file you can point at them too:

```python
plot.show(names=True)
```

```{.python .skip}
plot.show(names=True).save("names.html")
```

## All names

{{graph_names}}
