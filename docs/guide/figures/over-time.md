# Values over time

Figures for repeated measurements, such as laboratory values, blood pressure, weight or drug
concentrations.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)
```

## Mean of each group

```python
safety.plot.means(
    advs,
    "CHG",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    x_axis={"label": "Visit"},
    y_axis={"label": "Change in blood pressure (mmHg)"},
)
```

The error bars are 95% confidence intervals. `stats="mean (se)"` and `stats="median (q1, q3)"` show other
statistics. `compare="Placebo"` shows the difference from placebo.

## One line per subject

The weight of 50 chicks. `highlight` emphasizes two of them:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.lines(
    chicks,
    "weight",
    time="day",
    id="chick",
    highlight=[24, 35],
    x_axis={"label": "Day", "ticks": "every 7"},
    y_axis={"label": "Weight (g)"},
)
```

`by="diet"` colors the lines by diet, `panels="diet"` draws one panel per diet, and `stats="mean"` adds the
mean as a thick line.

## Drug concentrations

The same means on a linear and on a logarithmic scale. The linear scale shows the peak concentration, and
the logarithmic scale the rate of elimination:

```python
adpc = pd.read_csv("data/adpc.csv")
safety.plot.concentration(
    adpc,
    "AVAL",
    time="HOUR",
    levels={"TRT01A": ["High Dose"]},
    limit=0.01,
    below="half",
    below_where={"AVALC": "<BLQ"},
    x_axis={"label": "Hours after the dose", "ticks": "every 4"},
    y_axis={"label": "Concentration (ug/mL)"},
)
```

`limit` is the lower limit of quantification. The method for values below it changes the mean, so `below`
is required: `"zero"`, `"half"`, `"limit"` or `"leave out"`. `below_where` identifies these values in your
data.

## Parameters

All parameters: [`ts.plot.means`](../../reference/plot/means.md), [`ts.plot.lines`](../../reference/plot/lines.md), [`ts.plot.concentration`](../../reference/plot/concentration.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
