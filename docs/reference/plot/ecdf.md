{{signature}}

## See also

| | |
|---|---|
| [`plot.histogram`](histogram.md) | The same values in bars |
| [`plot.boxplot`](boxplot.md) | Median and spread, shorter |
| [`plot.waterfall`](waterfall.md) | One bar for each person |
| [Words of all figures](index.md#words-of-all-figures) | Colors, axes, legend and size |
| [Counts and shapes](../../guide/figures/counts.md) | The guide to it |

## Parameters

`data`
:   Your table, from pandas or Polars, with one row for each person. If a person has several rows,
    choose one with `where={"AVISIT": "Week 24"}`, or make a small figure for each visit with
    `panels="AVISIT"`.

`value`
:   The column with the numbers, for example `"CHG"` for the change since the start. The percents
    are of the people with a value. A note counts the others.

`count`
:   From which side the people are counted.

    - `"at or below"`: the line goes up. At -4 it says how many people have -4 or less. Take it if a
      low number is good.
    - `"at or above"`: the line goes down. At 5 it says how many people have 5 or more. Take it if a
      high number is good.

    The percents that `x_lines=` adds to the legend are counted from the same side.

`legend_numbers`
:   What stands beside the names in the legend.

    - `True`: everything that is known. This is what you get.
    - A word, or a list in your order: `legend_numbers=["n", "x_lines"]`. The words are `"n"` (how
      many patients) and `"x_lines"` (how many reached each line of `x_lines=`).
    - A text with your digits: `"{count}/{n} ({percent:.0f}%)"`.
    - A dictionary with your own headings. The value is a word or such a text.
    - `False`: only the names.

    `"x_lines"` needs `x_lines=`.

## Examples

The data are from a public CDISC study: `adsl` has one row for each patient, `adqs` one row for each
memory test. On this test a lower number is better, so a change below 0 is good.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01P": "Treatment", "CHG": "Change of the memory score"},
)
```

### The whole distribution

Choose a value on the lower axis. The height of the line is the percent of patients with this value
or a lower one. You can leave out `value=`, as the next examples do.

```python
week_24 = {"AVISIT": "Week 24"}
efficacy.plot.ecdf(adqs, value="CHG", where=week_24)
```

### `x_lines=`: how many reach a value?

A line at a value also adds a column to the legend. It counts the patients who reach this value.

```python
efficacy.plot.ecdf(adqs, "CHG", where=week_24, x_lines={-4: "4 points better"})
```

Two values, two columns:

```python
efficacy.plot.ecdf(
    adqs, "CHG", where=week_24, x_lines={-7: "7 points better", 0: "Not worse"}
)
```

### `count=`: at or below, at or above

`"at or below"` is what you get if you write nothing. Write `"at or above"` if more is better. Here:
how many patients stayed on the treatment for 12 weeks or more?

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

Any data frame works. Here are the 189 children of `births`:

```python
births = pd.read_csv("data/births.csv")
ts.plot.ecdf(
    births,
    "birth_weight",
    x_lines={2500: "Low birth weight"},
    labels={"birth_weight": "Birth weight (g)"},
)
```

### `line_types=` and `colors=`: the look of each line

```python
efficacy.plot.ecdf(
    adqs,
    "CHG",
    where=week_24,
    line_types={"Placebo": "dotted", "Low Dose": "dashed", "High Dose": "solid"},
    colors={"Placebo": "#777777", "Low Dose": "#4c8bbf", "High Dose": "#1b3f7a"},
)
```

### `panels=`: a small figure for each value

```python
efficacy.plot.ecdf(
    adqs, "CHG", where={"AVISIT": ["Week 8", "Week 24"]}, panels="AVISIT"
)
```

### `legend_numbers=`: what stands beside the names

`"n"` is the number of patients. `"x_lines"` is how many reached each line that you draw with
`x_lines=`. `legend_numbers=False` leaves only the names.

```python
efficacy.plot.ecdf(
    adqs,
    "CHG",
    where=week_24,
    x_lines={0: "No change"},
    legend_numbers={"At or below 0": "{count}/{n} ({percent:.0f}%)"},
)
```

### When something is wrong

The table has a row for each visit. A percent of patients needs one value for each patient, so
choose the visit:

```{.python .error}
efficacy.plot.ecdf(adqs, "CHG")
```

A word that is not known stops, and the message shows the right ones:

```{.python .error}
efficacy.plot.ecdf(adqs, "CHG", where=week_24, count="above")
```
