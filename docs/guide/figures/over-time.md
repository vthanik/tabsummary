# Values over time

Laboratory values, blood pressure, weight or drug concentration: anything that is measured again and
again.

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

## The mean of each group

```python
safety.plot.means(
    advs,
    "CHG",
    time="AVISIT",
    where={"PARAMCD": "SYSBP"},
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    x_axis={"label": "Visit"},
    y_axis={"label": "Change of the blood pressure (mmHg)"},
)
```

The bars are 95% intervals. `stats="mean (se)"` or `stats="median (q1, q3)"` draws something else.
`compare="Placebo"` shows the difference to placebo.

## One line for each person

The weight of 50 chicks. `highlight=` names the two that you want to talk about:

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

`by="diet"` gives each diet its color, `panels="diet"` gives each diet its own small figure, and
`stats="mean"` adds the mean as a thick line.

## Drug concentration

The same means on two axes. The normal axis shows the peak, and the log axis shows how fast the drug
leaves the blood:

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

`limit=` is the lowest value that the laboratory can measure. What a value below it counts changes the
mean, so you must say it with
`below=`: `"zero"`, `"half"`, `"limit"` or `"leave out"`. `below_where=` says how your data mark
such a value.

## Parameters

Every parameter with its default: [`ts.plot.means`](../../reference/plot/means.md), [`ts.plot.lines`](../../reference/plot/lines.md), [`ts.plot.concentration`](../../reference/plot/concentration.md). Colors, axes and lines are the same in
all figures: [Figures](../figures.md#change-anything).
