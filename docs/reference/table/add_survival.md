{{signature}}

Each subject has one time: until the event, or until the last contact if the event did not happen. Subjects without
the event are censored. The method uses their time as far as it is known.

## See also

| | |
|---|---|
| [`Table.add_comparison`](add_comparison.md) | Hazard ratio, log-rank test, difference at a time |
| [`Table.add_model`](add_model.md) | Cox model with several predictors |
| [`concat`](../concat.md) | One line above several steps |
| [`plot.survival`](../plot/survival.md) | Draw the curves |
| [Survival analysis](../../guide/survival.md) | User guide |

## Parameters

`time`
:   Variable with the time to the event, or to the last contact of a subject without it, for example
    `time="days"`. It holds numbers from 0 upwards. Needed.

    Its label stands above the median, for example with `labels={"AVAL": "Overall survival"}` in the
    [table](../table.md).

`time_unit`
:   Unit of the time in the data, for example `time_unit="days"`. Needed. It stands in the labels, such as
    "At 180 days". Any other text, such as `"cycles"`, prints as it is.

`display_unit`
:   Unit that prints, if it is another one: `"days"`, `"weeks"`, `"months"` or `"years"`. A month has 30.4375 days
    and a year 365.25 days, and a note says so. The times in `times` and in `"mean time to 12"` are then in this unit
    too. Default: the unit of the data.

`event`
:   What means that the event happened. Needed. All other subjects are censored.

    - One value, for example `{"died": 1}`. In ADaM data `CNSR` is 0 for an event: `{"CNSR": 0}`.
    - One of several values, for example `{"outcome": ["died", "transplant"]}`.
    - Several variables: all conditions must be true, and a note says so: "An event needs death = 1 and stroke = 1."

    Look at the row of the events in your table. A number that is far too high means that 0 and 1 are the wrong way
    round. Subjects without a time, or with an empty cell in this variable, are excluded, and a note counts them.

`times`
:   Times with a row of their own, in the unit that prints.

    - One number or a list, for example `times=365` or `times=[6, 12]`.
    - Equal steps up to the last time of the data, for example `times="every 6"`. 0 is not included.
    - Equal steps from one time to another, for example `times="0 to 24 by 6"`. Both ends are included.

    A time after the last follow-up of a treatment prints NE. Default: no such rows.

`stats`
:   The rows, as one text, a list, or a dictionary with your own labels.

    - `"events (%)"`, `"censored (%)"`: number and percentage of subjects with and without the event.
      `"events/n"` prints the events and the number of subjects.
    - `"median (ci)"`, `"q1, q3"`: times at which half, a quarter and three quarters had the event. NE if the curve
      does not go down so far.
    - `"min, max"`: shortest and longest time. A plus sign marks a censored one.
    - `"follow-up"`: median follow-up time, from the reverse Kaplan-Meier method.
    - `"mean time to 12 (ci)"`: mean event-free time up to 12, that is, the area under the curve.
    - `"event-free (ci)"` or `"event-free (se)"`: percentage without the event at each time in `times`.
    - `"at risk"`: subjects under observation at each time in `times`.
    - `"cumulative events"`: subjects with the event up to each time in `times`.

    The interval is a 95% interval. Another level stands in the word, for example `"median (90% ci)"`. Default:
    events, censored, median and quartiles, and `"event-free (ci)"` if there are times in `times`.

`where`
:   Uses only these records in this step, for example `where={"PARAMCD": "OS"}`. The conditions are written as in
    [`table`](../table.md), and the `where` of the table applies too. The steps before and after this one do not change.
    Default: all records of the table.

`data`
:   Another data frame for this step, for example `data=adtte`. It is joined with the subjects, as in
    [`table`](../table.md), so N and the treatments stay the same.

    The step then starts without the `where` of the table. If the table has a filter and `data` has this variable too,
    the step stops and asks: write the condition again, or `where={}` for all records. The next step uses the data of
    the table again. Default: the data of the table.

`per_subject`
:   Chooses one value for each subject in this step, for example
    `per_subject={"CUTOFF": "highest"}`. It is written as in [`table`](../table.md), and replaces
    the rule of the table for this variable. Default: as in the table.

`row_groups`
:   Variables with a name for each value inside this step, for example `row_groups="PARAM"`. `[]` is a step without the
    row groups of the table. Default: the row groups of the table.

`label`
:   The name of the variable with the time in this step.

    - A text, for example `label="Overall survival"`. It prints in place of the name of the variable, and the unit
      follows it. One statistic as text, `stats="median (ci)"`, stands in this row, and a list stands below it.
    - `False` leaves the name out.

    Default: the name of the variable in `time`, or its label.

## Examples

`lung` is a published study of 228 patients with lung cancer, one row for each patient:

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
patients = ts.table(lung, one_row_per_subject=True, columns="sex", labels={"days": "Survival"})
```

### `time=`: the variable with the time

`time` names the variable with the time of each patient, until death or until the last contact. Its label stands above
the median:

```python
patients.add_survival(time="days", time_unit="days", event={"died": 1})
```

### `time_unit=`: the unit of the time

`time_unit` says what the numbers in the variable are. It stands in the labels, here behind "Survival":

```python
in_weeks = ts.table(
    lung.assign(weeks=lung["days"] / 7), one_row_per_subject=True, columns="sex", labels={"weeks": "Survival"}
)
in_weeks.add_survival(time="weeks", time_unit="weeks", event={"died": 1})
```

### `event=`: what means that it happened

In these data, `died` is 1 for a patient who died and 0 for one who was alive at the last contact. The value 1 is the
event, and all others are censored. To look only at the numbers of both, name them in `stats`:

```python
patients.add_survival(
    time="days",
    time_unit="days",
    event={"died": 1},
    stats=["events (%)", "censored (%)"],
)
```

### `label=`: the line above the rows

`label` stands in place of the name of the variable with the time. The unit of the time follows it:

```python
patients.add_survival(
    time="days", time_unit="days", event={"died": 1}, label="Overall survival"
)
```

The text in the step wins over `labels` of the table. [Which text wins](add_count.md#label-the-line-above-the-rows)

### `display_unit=`: another unit in the table

The data are in days, and the table is in months:

```python
patients.add_survival(
    time="days", time_unit="days", display_unit="months", event={"died": 1}
)
```

### `times=`: the percentage without the event at a time

The percentage alive after 180 and 365 days. The times are in the unit that prints, so they would be months with
`display_unit="months"`:

```python
patients.add_survival(
    time="days", time_unit="days", event={"died": 1}, times=[180, 365]
)
```

### `stats=`: what stands in a cell

One row for each entry of the list. `"follow-up"` is the median time of observation, and `"mean time to 12"` the mean
time alive during the first 12 months:

```python
patients.add_survival(
    time="days",
    time_unit="days",
    display_unit="months",
    event={"died": 1},
    stats=["events/n", "median (90% ci)", "min, max", "follow-up", "mean time to 12 (ci)"],
)
```

### A row for each time

With `stats_in_columns=True` the numbers of each time stand beside each other:

```python
(
    ts.table(lung, one_row_per_subject=True, columns="sex", stats_in_columns=True).add_survival(
        time="days",
        time_unit="days",
        event={"died": 1},
        times="every 180",
        stats=["at risk", "cumulative events", "event-free (ci)"],
    )
)
```

### `row_groups=`: a name for each value

`adtte` has two rows for each subject of a simulated cancer trial: overall survival and survival without
progression. `CNSR` is 0 for an event. A label for each endpoint keeps them apart:

```python
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P", where={"ITTFL": "Y"})
months = {"time": "AVAL", "time_unit": "months", "event": {"CNSR": 0}}
(
    efficacy.table(adtte, labels={"AVAL": "Time"})
    .add_survival(row_groups="PARAM", times=12, **months)
    .add_comparison("hazard ratio (ci)", "p-value", reference="Chemotherapy")
)
```

`months` is a dictionary with the words that several examples share. `**months` passes them on. If all steps of the
table need these labels, write `row_groups` in [`table`](../table.md).

### `where=`: use only some records

Only overall survival, which has the code `OS`. `where` holds for this step only:

```python
efficacy.table(adtte, labels={"AVAL": "Overall survival"}).add_survival(
    where={"PARAMCD": "OS"}, **months
)
```

### `data=`: rows from another data frame

The table is about the subjects. The second step takes the times from `adtte`. The treatments and N are the same:

```python
(
    efficacy.table(labels={"AVAL": "Overall survival"})
    .add_count("SEX")
    .add_survival(data=adtte, where={"PARAMCD": "OS"}, **months)
)
```

### `per_subject=`: one value for each subject

A survival table needs one time for each subject. If the data have several, `per_subject` chooses one. Here each patient
stands twice in the data: at the end of the first year, and at the end of the study. `"highest"` takes the later one:

```python
year_1 = lung.assign(
    cutoff=1,
    days=lung["days"].clip(upper=365),
    died=lung["died"].where(lung["days"] <= 365, 0),
)
twice = pd.concat([year_1, lung.assign(cutoff=2)])
ts.table(twice, id="patient", columns="sex", labels={"days": "Survival"}).add_survival(
    time="days", time_unit="days", event={"died": 1}, per_subject={"cutoff": "highest"}
)
```

### Methods

- The intervals of the median and of the percentages use the log-log transformation, as SAS does by default. The
  limits then stay between 0 % and 100 %. The R package `survival` uses the logarithm by default, so its limits
  differ a little. The estimates are the same.
- The standard error comes from the formula of Greenwood.
- The interval of the mean time is a Wald interval.

### Errors

Nobody says what the event is:

```{.python .error}
patients.add_survival(time="days", time_unit="days")
```

A mean time without its end:

```{.python .error}
patients.add_survival(
    time="days", time_unit="days", event={"died": 1}, stats="mean time (ci)"
)
```

Two endpoints of one subject in the same place:

```{.python .error}
print(
    efficacy.table(adtte).add_survival(
        time="AVAL", time_unit="months", event={"CNSR": 0}
    )
)
```
