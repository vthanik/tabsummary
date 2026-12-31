{{signature}}

## See also

| | |
|---|---|
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Hazard ratio and log-rank test |
| [`Result.subgroups`](subgroups.md) | Repeat a comparison in subgroups |
| [`plot.survival`](plot/survival.md) | Kaplan-Meier curves |
| [`model`](model.md) | Regression models, with odds ratios, hazard ratios or adjusted means |
| [Time to event](../guide/survival.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject. If it contains several endpoints for a subject, such
    as survival and progression, select one with `where`, or use `within` for one block each, and
    pass `id`. A subject that would be counted twice then raises an error.

    Without `id`, each row counts as a subject. A note warns you if the data seem to contain each
    subject several times.

`time`
:   Column with the time to the event, or to the last contact for subjects without the event. It
    must contain numbers from 0 upwards, or the difference of two dates, which is a number of days.

    - The name of a column, for example `time="days"`. The label is the label of the column, or its
      name.
    - A dictionary with your own label, for example `time={"days": "Survival (days)"}`.

`event`
:   Condition that defines the event, for example `event={"died": 1}`. All other subjects are
    censored.

    - One value, for example `{"died": 1}`. In ADaM data, the column for censoring, `CNSR`, is 0 for
      an event: `{"CNSR": 0}`.
    - One of several values, for example `{"outcome": ["died", "transplant"]}`.
    - Any value except one, for example `{"outcome": "!=alive"}`, or a comparison, for example
      `{"grade": ">=3"}`.
    - A column of true and false, for example `{"died": True}`.
    - Several columns: all conditions must be true.

    An empty cell cannot be the event: `None` raises an error. Fill the column first, for example with
    `data["reason"].fillna("Completed")`. If the value does not occur in the data, a warning says so.

    Check the row `Events` of the table. A number that is far too high means that 0 and 1 are the
    wrong way round. For empty cells, see `empty`.

`empty`
:   Meaning of an empty cell in the column of `event`.

    - `"no"`: the event did not occur. Use it if the column is filled only for subjects with the
      event.
    - Left out: unknown. The subject is excluded, and a note counts the excluded subjects.

`by`
:   Column that defines the groups, for example the treatment. Each of its values becomes a column
    of the table, with N in the heading.

    - One column, for example `by="TRT01A"`.
    - Two columns, for example `by=["TRT01A", "SEX"]`. The headings of the first stand above those of
      the second.

    Default: one column with all subjects, or the groups of [`ts.subject_data`](subject_data.md).

`id`
:   Column that identifies the subject. Required with `out_of`, and for data with several rows for a
    subject.

`out_of`
:   Data frame with all subjects, one row each. Use it if `data` does not contain every subject, or
    does not contain the groups. N and the groups are then taken from this data frame. Both data
    frames need the `id` column.

    For several tables of the same study, define the subjects once with
    [`ts.subject_data`](subject_data.md).

    N in the heading counts all subjects. The percent of events is based on the subjects with a
    time, and a note counts those without one.

`where`
:   Selects rows of `data`. Default: all rows.

    - The column has one value, for example `{"PARAMCD": "OS"}` for overall survival.
    - The column has one of several values, for example `{"PARAMCD": ["OS", "PFS"]}`.
    - A numeric comparison with `>`, `>=`, `<` or `<=`, for example `{"age": ">=65, <75"}`. A comma
      joins two of them.
    - The cell is empty, for example `{"ecog": None}`.
    - Any value except one, or an empty cell, for example `{"ecog": "!=3"}`.

    If you name several columns, all conditions must be true.
    [All conditions](../guide/order.md#select-rows-with-where), also for dates.

`within`
:   Column that splits the table into blocks, one below the other. A list nests the blocks.

    - A column that names the endpoint, for example `within="PARAM"`: survival and progression in one
      table.
    - A column of the subjects, for example `within="sex"`: separate curves for women and men.
    - A dictionary, for example `within={"PARAM": "Endpoint"}`: the same blocks, and the label is
      printed above the rows.

    To see the treatment effect in subgroups, use [`.subgroups()`](subgroups.md).

`at`
:   Times at which the table shows the percent without the event. In a study of survival, this is
    the percent alive.

    - A list of times, for example `at=[180, 365]`, or a single number, for example `at=365`.
    - A sequence from one time to another in equal steps, for example `at="180 to 720 by 180"`.
    - Equal steps up to the last time in the data, for example `at="every 365"`. 0 is not included.

    The numbers are in the unit of the table: months if you set `show_in="months"`. Then write `at=[6, 12]`:
    `at=[12, 365]` adds a row for month 365. A time after the last time of a group often cannot be estimated,
    and the cell shows `NE`. [What each form shows](#at-survival-at-fixed-times). Without `at`, the table
    has no such rows, and `.stats()` does not accept `at risk`, `cumulative events` and `event-free`.

`across`
:   `across="stats"` puts the statistics of each time into columns of their own below each group: the
    times are the rows. Requires `at`. It shows the statistics that belong to a time: `at risk`,
    `cumulative events` and `event-free`. Default: `None`, everything in rows.
    [Example](#across-the-statistics-as-columns).

`time_unit`
:   Unit of the time in the data, for example `time_unit="days"`. It appears in the labels, such as
    "At 180 days", and does not change a number. Any text works, for example `"cycles"`, but `show_in` needs
    `"days"`, `"weeks"`, `"months"` or `"years"`.

`show_in`
:   Unit to convert the times to. Requires `time_unit`.

    - `"days"`
    - `"weeks"`: 7 days
    - `"months"`: 30.4375 days
    - `"years"`: 365.25 days

    `at` is then also in this unit, and so is the number in `"mean time to 12"` of `.stats()`. A note gives the
    length of a month or a year.

`method`
:   Transformation used for the confidence intervals of the curve and the median. The estimates do
    not change.

    - `"log-log"`: the default of SAS. The limits stay between 0% and 100%.
    - `"log"`: the default of the R package `survival`. An upper limit above 100% is cut to 100%.
    - `"plain"`: a symmetric interval. Not recommended for small groups or near 0% and 100%.

    A note names the method.

`levels`
:   Order and names of the groups in `by` and of the blocks in `within`.

    - A list sets the order, for example `{"TRT01P": ["Chemotherapy", "New drug"]}`.
    - A dictionary also renames, for example `{"ecog": {"ECOG 0": 0, "ECOG 1": 1}}`. The new name
      comes first, then the value in the data.
    - A list on the right combines values, for example
      `{"ecog": {"ECOG 0 or 1": [0, 1], "ECOG 2 or 3": [2, 3]}}`.
    - A comparison makes categories of a number, for example `{"age": {"Below 65": "<65", "65 or more": ">=65"}}`.
      [Rules and an example](../guide/order.md#make-categories-of-a-number).

    A group that you do not list is excluded, and a note counts it. By default, the order [comes
    from the data](../guide/order.md#set-the-order-of-the-values).

`pool`
:   Adds a column that combines groups, for example `pool={"ECOG 0 or 1": ["ECOG 0", "ECOG 1"]}`. The
    key is the heading of the new column. Use the names of the groups as the table shows them. The
    original groups stay in the table.

    Two combined groups may share a group. With two columns in `by`, `pool` combines groups of the first.

`total`
:   Adds a column at the right with all subjects of the groups in the table, with its own curve and median. The
    groups that `levels` leaves out are not in it.

    - `True`: with the heading `Total`.
    - A string: with your own heading, for example `total="All patients"`.
    - `False`: no such column.

    With two columns in `by`, there is one such column for each value of the second. Without `by`, `total`
    has no effect.

`labels`
:   Labels for your columns, for example `labels={"days": "Survival (days)"}`. One dictionary can
    serve all tables, because names that a table does not use are ignored. A label in `time` takes
    precedence.

    You do not need `labels` if the data frame has its labels in `data.attrs["labels"]`. [Where
    labels come from](../guide/names.md).

`confidence`
:   Confidence level of the intervals, between 0 and 1: `confidence=0.90` gives 90% intervals. It
    applies to the median, the curve and the hazard ratio.

## Examples

`lung` is a published study of 228 patients with lung cancer, one row for each patient. `adsl`
and `adtte` are the data sets of a simulated cancer trial. `adtte` has two rows for each
subject: overall survival (`OS`) and progression-free survival (`PFS`).

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
```

### `time=` and `event=`: time and event indicator

`event={"died": 1}` defines the value that means an event. Subjects with any other value are
censored at their time:

```python
ts.survival(lung, time="days", event={"died": 1})
```

A dictionary in `time` sets the label. `by` adds a column for each group:

```python
ts.survival(lung, time={"days": "Survival (days)"}, event={"died": 1}, by="sex")
```

### `event=`: other ways to define the event

In ADaM data, `CNSR` is 0 for an event:

```python
deaths = adtte[adtte["PARAMCD"] == "OS"]
ts.survival(deaths, time={"AVAL": "Survival (months)"}, event={"CNSR": 0})
```

The value can be a string, and a list means "one of these values". `liver` is a study of a liver
disease, in which death and transplant both count as events:

```python
liver = pd.read_csv("data/liver.csv")
ts.survival(
    liver,
    time={"days": "Time to death or transplant (days)"},
    event={"outcome": ["died", "transplant"]},
    by="treatment",
)
```

### `at=`: survival at fixed times

The curve gives a value for every time, so the time need not occur in the data. In `lung`, the last time is
day 1022:

| `at` | Rows of the table | Remark |
|---|---|---|
| `365` | 365 | |
| `[365, 180]` | 365, 180 | The order of the list |
| `"180 to 720 by 180"` | 180, 360, 540, 720 | Both ends are included |
| `"0 to 720 by 180"` | 0, 180, 360, 540, 720 | At 0, 100% are without the event, unless somebody has it at time 0 |
| `"every 365"` | 365, 730 | 0 is not included |

A negative time raises an error, and so does a step that is longer than the last time. Several times in one
text, such as `"180, 365"`, are not possible: write a list.

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at=[180, 365])
```

From one time to another in equal steps:

```python
ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at="0 to 720 by 180"
).stats(["at risk", "event-free (ci)"])
```

In equal steps up to the last time:

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at="every 365")
```

### `across=`: the statistics as columns

Each time has one row:

```python
by_time = ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at=[180, 365], across="stats"
)
by_time
```

`.stats()` chooses the columns:

```python
by_time.stats(["at risk", "event-free (se)"])
```

### `time_unit=`: the unit of time

| You want | Write |
|---|---|
| The unit in the labels | `time_unit="days"` |
| Data in days, table in months | `time_unit="days", show_in="months"` |
| Data in months, table in days | `time_unit="months", show_in="days"` |
| A unit of your own, without conversion | `time_unit="cycles"` |

The unit is shown in the table. It does not change the numbers:

```python
ts.survival(
    lung,
    time={"days": "Survival"},
    event={"died": 1},
    by="sex",
    at=[180, 365],
    time_unit="days",
)
```

### `show_in=`: convert the unit

The data are in days, the table is in months. The times in `at` and in `mean time to 12` are then in months
too:

```python
ts.survival(
    lung,
    time={"days": "Survival"},
    event={"died": 1},
    by="sex",
    at=[6, 12],
    time_unit="days",
    show_in="months",
).stats(["median (ci)", "mean time to 12 (ci)", "event-free (ci)"])
```

In weeks:

```python
ts.survival(
    lung,
    time={"days": "Survival"},
    event={"died": 1},
    by="sex",
    time_unit="days",
    show_in="weeks",
).stats("median (ci)")
```

In years:

```python
ts.survival(
    liver,
    time={"days": "Survival"},
    event={"outcome": "died"},
    by="treatment",
    at=[5, 10],
    time_unit="days",
    show_in="years",
)
```

### `method=`: the interval method

The default is `"log-log"`, as in SAS:

```python
ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at=[365], method="log-log"
).stats(["median (ci)", "event-free (ci)"])
```

`"log"` is the default of the R package `survival`:

```python
ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at=[365], method="log"
).stats(["median (ci)", "event-free (ci)"])
```

`"plain"` gives a symmetric interval:

```python
ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at=[365], method="plain"
).stats(["median (ci)", "event-free (ci)"])
```

### `confidence=`: the confidence level

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", confidence=0.90).stats(
    "median (ci)"
)
```

### `where=`: select rows

`adtte` contains two endpoints for each subject: overall survival (`OS`) and progression-free survival
(`PFS`). Select one, or show [both in one table](#within-one-block-for-each-value):

```python
ts.survival(
    adtte,
    time={"AVAL": "Progression-free survival (months)"},
    event={"CNSR": 0},
    where={"PARAMCD": "PFS"},
)
```

### `id` and `out_of=`: groups from another data frame

`adtte` does not contain the treatment. `out_of` is the data frame with all subjects, and `id`
the column that both have:

```python
ts.survival(
    adtte,
    time={"AVAL": "Overall survival (months)"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
    by="TRT01P",
    id="USUBJID",
    out_of=adsl,
)
```

If you create more than one table, define the subjects once with
[`ts.subject_data`](subject_data.md):

```python
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)
overall = efficacy.survival(
    adtte,
    time={"AVAL": "Overall survival (months)"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
)
overall
```

### `within=`: one block for each value

Both endpoints in one table:

```python
efficacy.survival(
    adtte, time={"AVAL": "Time (months)"}, event={"CNSR": 0}, within="PARAM"
).stats(["events (%)", "median (ci)"])
```

Each endpoint has its own hazard ratio and p-value:

```python
efficacy.survival(
    adtte, time={"AVAL": "Time (months)"}, event={"CNSR": 0}, within="PARAM"
).stats(["events (%)", "median (ci)"]).compare("Chemotherapy").p_values()
```

### `levels=`: order, names and combined groups

The new name comes first, then the value in the data. A list on the right combines values:

```python
ts.survival(
    lung,
    time="days",
    event={"died": 1},
    by="ecog",
    levels={"ecog": {"ECOG 0": 0, "ECOG 1": 1, "ECOG 2 or 3": [2, 3]}},
).stats(["events (%)", "median (ci)"])
```

A comparison makes groups of a number:

```python
ts.survival(
    lung,
    time="days",
    event={"died": 1},
    by="age",
    levels={"age": {"Below 60": "<60", "60 to 69": range(60, 70), "70 or older": ">=70"}},
).stats(["events (%)", "median (ci)"])
```

### `pool=`: add a combined group

```python
ts.survival(
    lung,
    time="days",
    event={"died": 1},
    by="ecog",
    levels={"ecog": {"ECOG 0": 0, "ECOG 1": 1, "ECOG 2 or 3": [2, 3]}},
    pool={"ECOG 0 or 1": ["ECOG 0", "ECOG 1"]},
).stats(["events (%)", "median (ci)"])
```

### `total=`: add a total column

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", total="All patients")
```

### `labels=`: label the columns

```python
ts.survival(
    lung,
    time="days",
    event={"died": 1},
    by="sex",
    labels={"days": "Survival (days)"},
)
```

### `empty="no"`: count empty cells as no event

In the CDISC study, `DCSREAS` is the reason for discontinuation. It is empty for subjects who
completed the study, and who therefore did not discontinue because of an adverse event:

```python
pilot = pd.read_csv("data/adsl.csv")
ts.survival(
    pilot,
    time={"TRTDURD": "Time to stop because of an adverse event (days)"},
    event={"DCSREAS": "Adverse event"},
    empty="no",
    by="TRT01A",
    at=[90, 180],
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
).stats(["events (%)", "event-free (ci)"])
```

### `.stats()`: choose the statistics

Numbers of subjects with and without an event:

```python
overall.stats(["n", "events", "censored (%)"])
```

Median, quartiles and range of the times:

```python
overall.stats(["q1 (ci)", "median (ci)", "q3 (ci)", "range"])
```

`follow-up` is the median follow-up time. `mean time to 24` is the restricted mean survival time
up to month 24:

```python
overall.stats(["follow-up (ci)", "mean time to 24 (ci)"])
```

`at risk`, `cumulative events` and `event-free` require times in `at`. `cumulative events` is the number of
subjects with the event up to this time:

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at=[180, 365]).stats(
    ["at risk", "cumulative events", "event-free (ci)"]
)
```

`event-free (se)` shows the standard error (Greenwood) instead of the interval:

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at=[180, 365]).stats(
    "event-free (se)"
)
```

### `.precision()`: set the decimals

Times that are converted to months have two decimals. Often, one is enough:

```python
ts.survival(
    lung,
    time={"days": "Survival"},
    event={"died": 1},
    by="sex",
    time_unit="days",
    show_in="months",
).stats(["median (ci)", "q1, q3"]).precision(median=".1f", q1=".1f", q3=".1f")
```

### Compare the groups

`.compare("Chemotherapy")` sets the reference group. A hazard ratio below 1 means that the event
occurs later in the other group. `.p_values()` adds the log-rank test:

```python
overall.compare("Chemotherapy").p_values()
```

With `strata`, subjects are compared only within the same disease stage:

```python
overall.compare("Chemotherapy", strata=["STAGE"]).p_values()
```

The hazard ratio in subgroups:

```python
subgroups = overall.compare("Chemotherapy", "hazard ratio (ci)").subgroups(
    ["SEX", "STAGE"]
)
subgroups
```

The same results as a [forest plot](plot/forest.md):

```python
subgroups.plot()
```

### The curve

```python
overall.plot()
```

The numbers of the curve are available too:

```python
curve = overall.tables["curve"]
curve[
    ["group", "time", "at_risk", "events", "estimate", "conf_low", "conf_high"]
].head()
```

### Errors

The mean of a time to an event cannot be calculated, because the times of censored subjects are
incomplete:

```{.python .error}
overall.stats("mean (sd)")
```

`event` requires a column and a value, not a column alone:

```{.python .error}
ts.survival(lung, time="days", event="died")
```
