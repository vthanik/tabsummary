# Several figures in one

An article often shows related figures as one, with the letters A, B and C. `ts.plot.combine` puts figures together
that you have already made. The data of the first example are simulated.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"SEX": "Sex", "STAGE": "Stage"},
)
overall = patients.survival(
    adtte, time={"AVAL": "Months"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
```

## Beside and below each other

First make each figure, with all its changes. Then put them in rows. Here, the curves and the best change in tumor
size stand beside each other, and the subgroups below them:

```python
curves = (
    overall.compare("Chemotherapy")
    .plot()
    .x_axis(label="Months", ticks="every 6")
    .y_axis(label="Alive (%)")
)
change = patients.plot.waterfall("BESTCHG").y_axis(label="Best change (%)")
effects = overall.compare("Chemotherapy", "hazard ratio (ci)").subgroups(["SEX", "STAGE"])

ts.plot.combine([[curves, change], [effects.plot()]], letters=True)
```

- Each inner list is one row: `[[curves, change], [effects.plot()]]`.
- The axes of a row stand at the same height.
- The notes stand together below. A note that belongs to one figure begins with its letter.

## One legend for all

If all figures would show the same legend, there is only one, at the bottom. If the names already stand at the
lines of every figure, there is none.

```python
adpc = pd.read_csv("data/adpc.csv")
treated = ts.subject_data(
    pd.read_csv("data/adsl.csv"),
    id="USUBJID",
    by="TRT01A",
    where={"TRT01A": ["Low Dose", "High Dose"]},
    labels={"AVAL": "Concentration (ug/mL)", "HOUR": "Hours"},
)
linear = treated.plot.concentration(adpc, "AVAL", x="HOUR").legend("bottom")
ts.plot.combine([linear, linear.y_axis(scale="log")])
```

These are the same concentrations twice, first on a linear and then on a logarithmic axis.

## Set the size

`.layout()` sets the size of the whole figure. The letters keep their size. A journal page is often 183 mm wide:

```{.python .skip}
both = ts.plot.combine([[curves, change]], letters=True, widths=[3, 2])
both.layout(width="183mm").save("figure-1.pdf")
```

`widths=[3, 2]` makes the first figure wider than the second, 3 to 2. `heights=[2, 1]` does the same for the rows. If the figures have no room, the message says
which width is enough.

## Put it in a report

`tabreport` places the combined figure on a page, with the titles above and the notes below:

```{.python .skip}
import tabreport as tr

tr.figure(both).title("Figure 1", "Overall survival and tumor size").save("figure-1.docx")
```

## Which way to choose

| You want | You write |
|---|---|
| The same figure for each sex, visit or test | [`panels="SEX"`](../../reference/plot/index.md#panels-one-panel-for-each-value) in the function |
| Different figures in one picture | `ts.plot.combine([[a, b]])` |
| Different figures, each on its own page | [`tr.save([...], "figures.pdf")`](../files.md#figures) |

All parameters: [`plot.combine`](../../reference/plot/combine.md).
