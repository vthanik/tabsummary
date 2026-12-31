# Values over time

Figures for repeated measurements, such as laboratory values, blood pressure, weight or drug
concentrations.

```python
import pandas as pd
import tabsummary as ts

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

Vital signs hold several tests. `panels` names the column with the tests, here `PARAM`, so each test gets a
panel:

```python
safety.plot.means(
    advs,
    "CHG",
    x="AVISIT",
    panels="PARAM",
    levels={"AVISIT": ["Week 8", "Week 16", "Week 24"]},
    labels={"AVISIT": "Visit", "CHG": "Change from baseline"},
)
```

The error bars are 95% confidence intervals. `stats="mean (se)"` and `stats="median (q1, q3)"` show other
statistics. `relative_to` shows the difference from one of the groups, for example from placebo with
`relative_to="Placebo"`.

For a figure of one test, select it with `where`:

```python
adlb = pd.read_csv("data/adlb.csv")
safety.plot.means(
    adlb,
    "AVAL",
    x="AVISIT",
    where={"PARAMCD": "BILI"},
    stats="median (q1, q3)",
    labels={"AVISIT": "Visit", "AVAL": "Bilirubin (umol/L)"},
)
```

`x` can be any column, not only a time. Here: the mean age of men and women in each treatment group. The
subjects are the data, so only the columns are named:

```python
safety.plot.means("AGE", x="SEX", labels={"AGE": "Age (years)", "SEX": "Sex"})
```

## One line per subject

The weight of 50 chicks. `highlight` emphasizes two of them:

```python
chicks = pd.read_csv("data/chicks.csv")
ts.plot.lines(
    chicks,
    "weight",
    x="day",
    id="chick",
    highlight=[24, 35],
    labels={"weight": "Weight (g)", "day": "Day"},
).x_axis(ticks="every 7")
```

`by` colors the lines by the values of a column, and `panels` draws one panel per value, for example with
`by="diet"` or `panels="diet"`. `stats="mean"` adds the mean as a thick line.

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

Over several days, `"every 6"` still counts hours, and `x_lines` marks each dose:
[drug concentration over two days](../../examples/figure-concentration.md).

`limit` is the lower limit of quantification. The method for values below it changes the mean, so `below`
is required: `"zero"`, `"half"`, `"limit"` or `"leave out"`. `below_where` identifies these values in your
data.

## States over time

A patient is in one state at a time, for example in treatment or already discontinued. The data have one row
for each patient and period. Here, each patient of the safety population is followed for 26 weeks:

```python
days = adsl[["USUBJID"]].assign(treated=adsl["TRTDURD"].clip(upper=182))
stopped = days[days["treated"] < 182]
periods = pd.concat(
    [
        days.assign(state="In treatment", start=0, end=days["treated"]),
        stopped.assign(state="Discontinued", start=stopped["treated"], end=182),
    ]
)
safety.plot.states(
    periods.dropna(subset=["start", "end"]),
    "state",
    start="start",
    end="end",
    levels={"state": ["Discontinued", "In treatment"]},
    x_axis={"ticks": "every 28", "label": "Days"},
)
```

The numbers below the axis are the patients who are followed at this time. They are the 100%.

## Parameters

All parameters: [`ts.plot.means`](../../reference/plot/means.md), [`ts.plot.lines`](../../reference/plot/lines.md), [`ts.plot.concentration`](../../reference/plot/concentration.md), [`ts.plot.states`](../../reference/plot/states.md). For colors, axes
and reference lines, see [Change the appearance](../figures.md#change-the-appearance).
