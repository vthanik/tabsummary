{{signature}}

## See also

| | |
|---|---|
| [`Result.compare`](compare.md), [`Result.p_values`](p_values.md) | Hazard ratio and log-rank test |
| [`Result.subgroups`](subgroups.md) | The hazard ratio in parts of the patients |
| [`plot.survival`](plot/survival.md) | The curve |
| [`model`](model.md) | Several factors at once (Cox model) |
| [Time to event](../guide/survival.md) | The guide to it |

## Parameters

`data`
:   The table with the times, from pandas or Polars. It has one row for each person. If it holds
    several times for a person, such as survival and time to progression, pick one with `where=` or
    make a block for each with `within=`.

    Write `id=` for such a table. The call then stops if a person would count twice. Without `id=`
    each row counts as another person. If your table then seems to hold each person several times, a
    note below the table says so.

`time`
:   The column that says how long each person was watched: up to the event, or up to the last time
    that the person was seen. It must hold numbers from 0 upwards, not dates.

    - A name, `time="days"`: the text in the table is the label of the column, or its name.
    - A dictionary, `time={"days": "Survival (days)"}`: the name in your data stands first, your
      text second.

`event`
:   What means "it happened". The column stands first, then the value: `event={"died": 1}`.
    Everybody with another value is censored: it had not happened when the person was last seen.

    - One value: `{"died": 1}`. In the data of a trial, `CNSR` is 0 if it happened: `{"CNSR": 0}`.
    - One of several values: `{"outcome": ["died", "transplant"]}`.
    - Two columns: both must be true.

    Look at the line "Events" of the table. If the number is far too high, 0 and 1 are the wrong way
    round. A person with an empty cell is left out, and a note counts them. See `empty=`.

`empty`
:   What an empty cell of the column in `event=` means.

    - `empty="no"`: it did not happen. Use it if only those with the event have a text in the
      column.
    - If you leave it out, nobody knows, and the person is left out of the table.

    This changes the result a lot. In the example below, 112 of 254 patients would be left out
    without it.

`by`
:   The column that holds the groups, for example the treatment. Each of its values becomes one
    column of the table, with N above it.

    - One name: `by="sex"`.
    - Two names, `by=["treatment", "sex"]`: two headings, the first one above the second.

    If you leave it out, the table has one column with everybody, or the groups that you named in
    [`ts.subject_data`](subject_data.md).

`id`
:   The column that names the person. You need it in two cases:

    - You use `out_of=`.
    - The table has several rows for a person. The call then checks that each person counts once.

`out_of`
:   The table with all people, one row for each. Take it if `data` does not hold everybody, or does
    not know the group. N and the groups in `by=` come from this table. Both tables must have the
    column that you name in `id=`.

    N in the heading counts everybody. The percent of events counts those with a time, and a note
    says how many have none.

`where`
:   Which rows of `data` are used. The column stands first, then what must be true:

    - One value: `{"PARAMCD": "OS"}`.
    - One of several values: `{"PARAMCD": ["OS", "PFS"]}`.
    - A rule for numbers with `>`, `>=`, `<` or `<=`: `{"age": ">=65"}`. Two rules together:
      `{"age": ">=65, <75"}`.
    - An empty cell: `{"ecog": None}`.

    With two columns, both must be true. If you leave it out, all rows are used.

`within`
:   Repeats all rows for each value of this column, with the value as a heading.

    - A column that names the time: `within="PARAM"` puts survival and time to progression into one
      table.
    - A column of the people: `within="sex"` makes a block for women and one for men, each with its
      own curve.
    - A list makes blocks inside blocks.

    To see whether a treatment works in each part of the people, [`.subgroups()`](subgroups.md) is
    shorter.

`at`
:   The times at which the table shows how many are still without the event. In a study of survival,
    this is how many are alive.

    - A list, `[180, 365]`, or one number, `at=365`.
    - `"180 to 720 by 180"`: from the first number to the second, in steps of the third.
    - `"every 365"`: in equal steps up to the last time in the data. It does not start at 0.

    The numbers count in the unit of the table: in days if the data have days, in months with
    `show_in="months"`. After the last time of a group the curve is often not known, and the table
    then shows "NE". If you leave `at=` out, there are no such rows, and `at risk` and `event-free`
    do not work in `.stats()`.

`time_unit`
:   What the time in your data counts, for example `time_unit="days"`. The text is printed behind
    the name of the time and in the rows of `at=`: "At 180 days". It changes no number.

    Any text works, such as `"cycles"`. For `show_in=` it must be one of `"days"`, `"weeks"`,
    `"months"` and `"years"`.

`show_in`
:   The unit of the table, if it is not the unit of your data. All times are calculated anew. It
    needs `time_unit=`.

    - `"days"`
    - `"weeks"`: 7 days
    - `"months"`: 30.4375 days
    - `"years"`: 365.25 days

    A note says how long a month or a year is, because some studies take 30 days. `at=` then counts
    in this unit too.

`method`
:   How the intervals of the curve and of the median are calculated. The curve and the median
    themselves stay the same, and so does the hazard ratio.

    - `"log-log"`: the default of SAS. The limits always stay between 0% and 100%. Take it if you
      have no reason for another one.
    - `"log"`: the default of the R package `survival`. Take it to get the same numbers as there. An
      upper limit above 100% is cut to 100%.
    - `"plain"`: the same distance to both sides of the curve. It is easy to explain, but not good
      for a small group or close to 0% and 100%, where the limits are cut.

    A note below the table names the method.

`levels`
:   The order and the names of the groups in `by=` and of the blocks in `within=`. The name of the
    column stands first, then one of these:

    - A list gives the order: `{"TRT01P": ["Chemotherapy", "New drug"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"ecog": {"ECOG 0": 0, "ECOG 1": 1}}`.
    - A list as the value joins values: `{"ecog": {"ECOG 0 or 1": [0, 1], "ECOG 2 or 3": [2, 3]}}`.

    A group that you do not name is left out, and a note counts it. If you write nothing, the order
    comes from the data. [How it is found](../guide/order.md#put-the-values-in-your-order).

`pool`
:   One more column for groups that you join: `pool={"ECOG 0 or 1": ["ECOG 0", "ECOG 1"]}`. Your
    text stands first, then the groups as the table shows them, so with the new names of `levels=`.
    The single groups stay.

`total`
:   One more column with everybody, at the right side. It has its own curve and median.

    - `True`: the heading is "Total".
    - A text: your own heading, `total="All patients"`.
    - `False`: no such column.

`labels`
:   The names of your columns as the reader sees them: `labels={"days": "Survival (days)"}`. One
    dictionary can serve all your tables, because each table takes only what it needs. A text in
    `time=` wins over it.

    You do not need it if your table has labels already, in `data.attrs["labels"]`. [Where they come
    from](../guide/names.md).

`confidence`
:   How sure all intervals are, as a number between 0 and 1: those of the median, of the curve and
    of the hazard ratio. `0.90` gives 90% intervals, which are narrower than those of 95%.

## Examples

`lung` is a published study of 228 patients with lung cancer, one row for each patient. `adsl` and
`adtte` are the files of a made-up cancer trial. `adtte` has two rows for each patient: one for
death (`OS`), one for progression of the disease or death (`PFS`).

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
```

### `time=` and `event=`: how long, and whether it happened

`event={"died": 1}` says which value means "it happened". Every other value means "not yet when
last seen": this patient is censored.

```python
ts.survival(lung, time="days", event={"died": 1})
```

A dictionary in `time=` gives your own text. `by=` makes one column for each group:

```python
ts.survival(lung, time={"days": "Survival (days)"}, event={"died": 1}, by="sex")
```

### `event=`: a trial, a text, several values

In the data of a trial, `CNSR` is 0 if it happened:

```python
deaths = adtte[adtte["PARAMCD"] == "OS"]
ts.survival(deaths, time={"AVAL": "Survival (months)"}, event={"CNSR": 0})
```

The value can be a text, and a list means "one of these". `liver` is a study of a liver disease,
and here a death or a transplant is the event:

```python
liver = pd.read_csv("data/liver.csv")
ts.survival(
    liver,
    time={"days": "Time to death or transplant (days)"},
    event={"outcome": ["died", "transplant"]},
    by="treatment",
)
```

### `at=`: how many are still without the event

A list of times, or one number:

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at=[180, 365])
```

From one time to another, in equal steps:

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at="180 to 720 by 180")
```

In equal steps up to the last time:

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at="every 365")
```

### `time_unit=`: say what the time counts

The unit is printed. It changes no number:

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

### `show_in=`: print another unit

The data have days, the table has months. `at=` then counts in months too:

```python
ts.survival(
    lung,
    time={"days": "Survival"},
    event={"died": 1},
    by="sex",
    at=[6, 12],
    time_unit="days",
    show_in="months",
)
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

### `method=`: how the limits of the curve are made

Without it the limits are `"log-log"`, as in SAS:

```python
ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at=[365], method="log-log"
).stats(["median (ci)", "event-free (ci)"])
```

`"log"` is the usual one in R:

```python
ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at=[365], method="log"
).stats(["median (ci)", "event-free (ci)"])
```

`"plain"` adds and subtracts the same on both sides:

```python
ts.survival(
    lung, time="days", event={"died": 1}, by="sex", at=[365], method="plain"
).stats(["median (ci)", "event-free (ci)"])
```

### `confidence=`: 90% or 99% intervals

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", confidence=0.90).stats(
    "median (ci)"
)
```

### `where=`: only some rows

`adtte` holds two times for each patient. Pick one:

```python
ts.survival(
    adtte,
    time={"AVAL": "Overall survival (months)"},
    event={"CNSR": 0},
    where={"PARAMCD": "OS"},
)
```

### `id` and `out_of=`: the groups stand in another table

`adtte` has no treatment. `out_of=` is the table with all patients, and `id=` is the column that
both tables have:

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

For more than one table, say it once with [`ts.subject_data`](subject_data.md):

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

### `within=`: a block for each value

Both times in one table:

```python
efficacy.survival(
    adtte, time={"AVAL": "Time (months)"}, event={"CNSR": 0}, within="PARAM"
).stats(["events (%)", "median (ci)"])
```

### `levels=`: order, names and joined groups

The new name stands first, the value of your data second. A list joins values:

```python
ts.survival(
    lung,
    time="days",
    event={"died": 1},
    by="ecog",
    levels={"ecog": {"ECOG 0": 0, "ECOG 1": 1, "ECOG 2 or 3": [2, 3]}},
).stats(["events (%)", "median (ci)"])
```

### `pool=`: one more column for joined groups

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

### `total=`: a column with everybody

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", total="All patients")
```

### `labels=`: names for your columns

```python
ts.survival(
    lung,
    time="days",
    event={"died": 1},
    by="sex",
    labels={"days": "Survival (days)"},
)
```

### `empty="no"`: an empty cell means that it did not happen

In the CDISC study `DCSREAS` says why a patient stopped. It is empty for those who completed the
study, so they did not stop because of an adverse event:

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

### `.stats()`: choose the rows

How many had the event, and how many did not:

```python
overall.stats(["n", "events", "censored (%)"])
```

The time until a quarter, half and three quarters had it, and the first and the last time:

```python
overall.stats(["q1 (ci)", "median (ci)", "q3 (ci)", "range"])
```

`follow-up` is how long the patients were watched. `mean time to 24` is the mean time without the
event, counted up to month 24:

```python
overall.stats(["follow-up (ci)", "mean time to 24 (ci)"])
```

`at risk` and `event-free` need the times of `at=`:

```python
ts.survival(lung, time="days", event={"died": 1}, by="sex", at=[180, 365]).stats(
    ["at risk", "event-free (ci)"]
)
```

### `.precision()`: fewer digits

Days shown in months get two decimals. One is often enough:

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

`.compare("Chemotherapy")` names the group that the others are compared with. The hazard ratio is
how fast the event comes with the new drug, divided by how fast it comes with chemotherapy. Below 1
it comes more slowly. `.p_values()` adds the log-rank test:

```python
overall.compare("Chemotherapy").p_values()
```

`strata=` compares patients only with others of the same stage:

```python
overall.compare("Chemotherapy", strata=["STAGE"]).p_values()
```

The hazard ratio in parts of the patients:

```python
overall.compare("Chemotherapy", "hazard ratio (ci)").subgroups(["SEX", "STAGE"])
```

### The curve

```python
overall.plot()
```

The numbers of the curve are in the table too:

```python
curve = overall.tables["curve"]
curve[
    ["group", "time", "at_risk", "events", "estimate", "conf_low", "conf_high"]
].head()
```

### When something is wrong

A time to an event has no plain mean, because some patients are still without the event:

```{.python .error}
overall.stats("mean (sd)")
```

`event=` needs the column and the value, not the column alone:

```{.python .error}
ts.survival(lung, time="days", event="died")
```
