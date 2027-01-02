# `tabsummary.plot.Figure`

Every function of `ts.plot` gives a `Figure`. Three rules are enough to change it:

1. **Every part that you see is a method with its name.** `plot.legend("upper right")` moves the legend,
   `plot.grid()` shows the grid, `plot.grid(visible=False)` hides it.
2. **A method that starts with `add_` puts in something new**, for example `plot.add_refline(x=12)`.
3. **What changes a statistic is an argument of the function**, for example `where=` and
   `confidence=`. Only `.add_comparison()` calculates something new.
   No method changes an estimate that is already there.

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
plot = ts.plot.survival(
    lung, time="days", event={"died": 1}, by="sex", time_unit="days", display_unit="months"
)
plot = (
    plot.x_axis(ticks="every 6")
    .legend("upper right")
    .group("Men", color="gray")
    .add_refline(x=12, label="Year 1")
)
plot
```

Each method gives a new figure and leaves the old one as it is. So write `plot = plot.grid()`, not only
`plot.grid()`. If two methods change the same part, the later one wins.

You do not know the name of a part? `plot.show(names=True)` writes it beside each one.

`ts.plot.Figure(data, x="week", by="arm")` starts an empty figure for [your own
numbers](figure/put-something-in.md).

{{methods}}
