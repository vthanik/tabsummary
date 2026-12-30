{{signature}}

## See also

| | |
|---|---|
| [`plot.histogram`](histogram.md) | Distribution of a numeric column |
| [`plot.boxplot`](boxplot.md) | Median, quartiles and outliers |
| [`plot.waterfall`](waterfall.md) | One bar for each subject, sorted by height |
| [Shared parameters](index.md#shared-parameters) | Colors, axes, legend and size, for all figures |
| [Counts and distributions](../../guide/figures/counts.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject. If a subject has several rows, select one with
    `where`, for example the row of one visit with `where={"AVISIT": "Week 24"}`, or draw a panel for
    each visit with `panels="AVISIT"`.

`value`
:   Column of numbers or dates, for example `"CHG"`, the change from baseline. Dates give a [calendar
    axis](../../guide/figures.md#dates-on-an-axis), for example for the enrollment of a trial. The
    percentages are based on the subjects with a value. A note counts the others.

`count`
:   Direction of the cumulative percent. The numbers that `x_lines` adds to the legend use the same
    direction.

    - `"at or below"`: rises. Use it if low values are good: at -4, it shows the percent with -4 or
      less.
    - `"at or above"`: falls. Use it if high values are good: at 5, it shows the percent with 5 or
      more.

`legend_numbers`
:   Results in the legend, beside the name of each group.

    - `True`: all available results.
    - `False`: names only.
    - `"n"`: the number of subjects.
    - `"x_lines"`: the number and percent of subjects who reach each line of `x_lines`.
    - A list of these names, for example `["n", "x_lines"]`.
    - A Python format, for example `"{count}/{n} ({percent:.0f}%)"`.
    - A dictionary with your own headings. Each value is a name or a format.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, and `adqs` one row
for each memory test. A lower score is better, so a negative change is an improvement.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01P": "Treatment", "CHG": "Change in cognitive score"},
)
```

### The whole distribution

The height of the curve at a value is the percent of subjects with this value or a lower one.
`value` is the second parameter, so its name can be left out, as in the next examples.

```python
week_24 = {"AVISIT": "Week 24"}
efficacy.plot.ecdf(adqs, value="CHG", where=week_24)
```

### `x_lines=`: mark a threshold

A reference line also adds a column to the legend, with the percent of subjects who reach this
value.

```python
efficacy.plot.ecdf(adqs, "CHG", where=week_24, x_lines={-4: "4 points better"})
```

Two values add two columns:

```python
efficacy.plot.ecdf(
    adqs, "CHG", where=week_24, x_lines={-7: "7 points better", 0: "Not worse"}
)
```

### `count=`: at or below, at or above

The default is `"at or below"`. Use `"at or above"` if higher values are better, for example for
the number of subjects who stayed on treatment for at least 12 weeks:

```python
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01A": "Treatment", "TRTDURD": "Days on treatment"},
)
safety.plot.ecdf(
    "TRTDURD",
    count="at or above",
    x_lines={84: "12 weeks"},
    x_axis={"ticks": "every 28"},
)
```

### Without groups

Any data frame works. These are the 189 children of `births`:

```python
births = pd.read_csv("data/births.csv")
ts.plot.ecdf(
    births,
    "birth_weight",
    x_lines={2500: "Low birth weight"},
    labels={"birth_weight": "Birth weight (g)"},
)
```

### `line_types=` and `colors=`: the style of the lines

```python
efficacy.plot.ecdf(
    adqs,
    "CHG",
    where=week_24,
    line_types={"Placebo": "dotted", "Low Dose": "dashed", "High Dose": "solid"},
    colors={"Placebo": "#777777", "Low Dose": "#4c8bbf", "High Dose": "#1b3f7a"},
)
```

### `panels=`: one panel for each value

```python
efficacy.plot.ecdf(
    adqs, "CHG", where={"AVISIT": ["Week 8", "Week 24"]}, panels="AVISIT"
)
```

### `legend_numbers=`: statistics in the legend

`"n"` is the number of subjects, and `"x_lines"` the number and percent of those who reach each line.
`legend_numbers=False` shows only the names.

```python
efficacy.plot.ecdf(
    adqs,
    "CHG",
    where=week_24,
    x_lines={0: "No change"},
    legend_numbers={"At or below 0": "{count}/{n} ({percent:.0f}%)"},
)
```

### Errors

The data have one row for each visit. The percent of subjects requires one value for each
subject, so select a visit:

```{.python .error}
efficacy.plot.ecdf(adqs, "CHG")
```

A value that does not exist. The message lists the possible ones:

```{.python .error}
efficacy.plot.ecdf(adqs, "CHG", where=week_24, count="above")
```
