{{signature}}

## See also

| | |
|---|---|
| [`plot.means`](means.md) | Mean of each group over time |
| [`plot.lines`](lines.md) | One line for each subject |
| [`plot.dose_response`](dose_response.md) | Mean or percent at each dose, with a fitted curve |
| [Values over time](../../guide/figures/over-time.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject and time. If it contains several analytes or specimens,
    select one with `where`.

`value`
:   Numeric column with the concentration. Text such as `<BLQ` is not allowed. Leave these cells
    empty and use `below_where`.

`time`
:   Column with the nominal time after the dose, such as 0.5, 1 and 2 hours. Do not use the actual
    sampling time, because it differs between subjects.

`stats`
:   Estimate and error bar, written as the estimate followed by the bar in parentheses.

    - `"mean (sd)"`: mean and standard deviation. The bar is one SD long in each direction. A multiple,
      such as 2 SD, is not possible.
    - `"mean (se)"`: mean and standard error.
    - `"mean (ci)"`: mean and confidence interval.
    - `"geometric mean (ci)"`: the usual summary of a concentration. All values of a group at a time
      must be above 0, otherwise it has no point and a note says so. See `below`.
    - `"median (q1, q3)"`: median and quartiles.
    - `"mean"`, `"median"` or `"geometric mean"`: no error bar.

    An error bar that reaches 0 or below has no lower end on the log axis. A note counts these bars.

`limit`
:   Lower limit of quantification, in the unit of the data: `limit=0.5`. Values below it are handled
    as set in `below`, and a line marks the limit on the log axis. A value equal to the limit is not
    below it. Default: all values are used as they are.

`below`
:   How values below the limit of quantification are handled. Required if there are any, because the
    choice affects the means. A note gives their number.

    - `"zero"`: set to 0. A geometric mean is then not possible.
    - `"half"`: set to half of the limit. Requires `limit`.
    - `"limit"`: set to the limit. Requires `limit`.
    - `"leave out"`: excluded. The mean is then too high if many values are below the limit.

`below_where`
:   Condition that identifies values below the limit if the data flag them with text, for example
    `below_where={"AVALC": "<BLQ"}`. Requires `below`. It can be combined with `limit`.

`scale`
:   Scale of the concentration axis.

    - `"both"`: two panels, linear at the left and logarithmic at the right.
    - `"linear"`: linear only.
    - `"log"`: logarithmic only. A straight decline indicates first-order elimination.

    `panels` requires `"linear"` or `"log"`. A mean of 0 cannot be drawn on a log axis, and a note
    says so.

`offset`
:   If `True`, the groups stand slightly beside each other, so that their error bars can be seen. A
    note says so. `False` draws all groups exactly at the time. Without error bars, they always stand
    there.

`bars`
:   Direction of the error bars. `"both"` is the default, `"up"` draws only the upper half.

`confidence`
:   Confidence level, between 0 and 1: `confidence=0.90` gives 90% intervals. It applies to `(ci)`
    in `stats`.

## Examples

`adpc` contains the concentration of the drug in the blood of each subject, from 0 to 16 hours
after the dose. It comes from a public CDISC study, but the values of the high dose are [partly
simulated](../../data.md). Before the dose, the concentration is below the limit of
quantification, and the text in `AVALC` is `<BLQ`. `patients` contains the 168 subjects on one
of the two doses.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adpc = pd.read_csv("data/adpc.csv")
patients = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y", "TRT01A": ["Low Dose", "High Dose"]},
    levels={"TRT01A": ["Low Dose", "High Dose"]},
    labels={"HOUR": "Hours after the dose", "AVAL": "Concentration (ug/mL)"},
)
```

### `value` and `time`: linear and log scale

The linear axis shows the peak, and the log axis the elimination of the drug. The bars are the
mean plus and minus one standard deviation. A mean of 0 cannot be shown on a log axis, as the
note states:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR")
```

### `scale=`: one scale only

The default is `"both"`. `"linear"` shows only the linear axis:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", scale="linear")
```

`"log"` shows only the log axis:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", scale="log")
```

### Without `ts.subject_data`

Any data frame works. Set the columns of the subject and the dose:

```python
with_dose = adpc.merge(adsl[["USUBJID", "TRT01A"]])
ts.plot.concentration(with_dose, "AVAL", time="HOUR", id="USUBJID", by="TRT01A")
```

### `limit=` and `below=`: values below the limit of quantification

`limit` is the lower limit of quantification, shown as a line on the log axis. `below` sets how
lower values are used. The choice changes the means, so there is no default. To make the
differences visible, the next figures use a limit of 0.2. At hour 16, all subjects on the low
dose are below it.

`"zero"` replaces them by 0. The mean at hour 16 is then 0 and cannot be shown on a log axis:

```python
low = {"time": "HOUR", "limit": 0.2, "scale": "log"}
patients.plot.concentration(adpc, "AVAL", **low, below="zero")
```

`"half"` replaces them by half of the limit, here 0.1:

```python
patients.plot.concentration(adpc, "AVAL", **low, below="half")
```

`"limit"` replaces them by the limit, here 0.2:

```python
patients.plot.concentration(adpc, "AVAL", **low, below="limit")
```

`"leave out"` excludes them. The mean is then based on the other subjects, and the low dose has
none at hour 16:

```python
patients.plot.concentration(adpc, "AVAL", **low, below="leave out")
```

The line on the log axis has the label `Limit`. `texts` changes it:

```python
patients.plot.concentration(
    adpc, "AVAL", **low, below="half", texts={"Limit": "LLOQ"}
)
```

### `below_where=`: values flagged with text

Often, such a value is recorded as text instead of a number. State which rows are below the
limit:

```python
no_zero = adpc.assign(AVAL=adpc["AVAL"].where(adpc["AVALC"] != "<BLQ"))
patients.plot.concentration(
    no_zero,
    "AVAL",
    time="HOUR",
    limit=0.01,
    below="half",
    below_where={"AVALC": "<BLQ"},
)
```

### `stats=`: choose estimate and error bar

In `adpc`, the subjects of a dose have nearly the same values, so the bars are very short. The
next examples use a small simulated study. The default is `"mean (sd)"`:

```python
drug = pd.DataFrame({
    "patient": [1, 2, 3, 4, 5, 6, 7, 8],
    "dose": ["50 mg"] * 4 + ["100 mg"] * 4,
    "1": [7.9, 11.8, 5.4, 8.5, 16.5, 21.6, 11.8, 17.2],
    "2": [10.2, 14.1, 7.5, 11.3, 21.4, 26.9, 16.6, 22.7],
    "4": [7.6, 9.8, 5.1, 8.0, 15.9, 19.3, 12.2, 16.8],
    "8": [3.1, 4.6, 2.2, 3.3, 6.6, 9.0, 4.7, 7.1],
    "12": [1.3, 2.1, 0.8, 1.4, 2.9, 4.1, 1.9, 3.0],
}).melt(["patient", "dose"], var_name="hour", value_name="level")
drug["hour"] = drug["hour"].astype(int)
study = {
    "value": "level",
    "time": "hour",
    "id": "patient",
    "by": "dose",
    "levels": {"dose": ["50 mg", "100 mg"]},
    "labels": {"hour": "Hours after the dose", "level": "Concentration (ng/mL)"},
}
ts.plot.concentration(drug, **study)
```

`"mean (se)"`: the standard error measures the precision of the mean.

```python
ts.plot.concentration(drug, **study, stats="mean (se)")
```

`"geometric mean (ci)"`: the usual average of concentrations, with its 95% confidence interval.
It is less affected by single high values.

```python
ts.plot.concentration(drug, **study, stats="geometric mean (ci)")
```

`"median (q1, q3)"`: the bar contains the middle half of the subjects.

```python
ts.plot.concentration(drug, **study, stats="median (q1, q3)")
```

`"mean"`: no bars.

```python
ts.plot.concentration(drug, **study, stats="mean")
```

A geometric mean requires values above 0. In `adpc`, all values before the dose are 0, so there
is no point at hour 0. The note states the reason:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", stats="geometric mean")
```

### `offset=`: groups exactly at the time

By default, the groups stand slightly beside each other, by at most 15% of the smallest distance of
two times. `False` draws them all at the same place:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", scale="linear", offset=False)
```

### `bars="up"`: only the upper half of the error bars

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", bars="up")
```

### `confidence=`: the confidence level

The level applies to `"geometric mean (ci)"` and `"mean (ci)"`:

```python
ts.plot.concentration(
    drug, **study, stats="geometric mean (ci)", confidence=0.9, scale="log"
)
```

### `numbers_below=`: the number of subjects at each time

```python
patients.plot.concentration(
    adpc, "AVAL", time="HOUR", scale="linear", numbers_below="n"
)
```

### `panels=`: one panel for each group

Select one axis with `scale`, because two axes for each group would be too small:

```python
patients.plot.concentration(adpc, "AVAL", time="HOUR", scale="log", panels="TRT01A")
```

### `line_types=`, `symbols=` and `colors=`: the style of the groups

A dictionary applies to some groups, a string to all:

```python
patients.plot.concentration(
    adpc,
    "AVAL",
    time="HOUR",
    line_types="solid",
    symbols={"Low Dose": "circle", "High Dose": "triangle"},
    colors={"Low Dose": "#86AEDD", "High Dose": "#1D4E9E"},
)
```

### `x_axis=` and `y_axis=`: the axes

`"every 4"` puts a mark every 4 hours, because `HOUR` contains hours. For profiles over several days, your own
words such as Day 1, and clock times, see
[hours and clock times](index.md#ticks-and-format-hours-and-clock-times).

```python
patients.plot.concentration(
    adpc,
    "AVAL",
    time="HOUR",
    x_axis={"ticks": "every 4", "label": "Hours"},
    y_axis={"label": "ug/mL, mean (SD)"},
)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

`below` has no default, because the choice affects the result:

```{.python .error}
patients.plot.concentration(adpc, "AVAL", time="HOUR", limit=0.2)
```

Two axes in each panel would be too small:

```{.python .error}
patients.plot.concentration(adpc, "AVAL", time="HOUR", panels="TRT01A")
```
