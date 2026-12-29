{{signature}}

## See also

| | |
|---|---|
| [`summary`](../summary.md) | A table of who completed and who stopped, and why |
| [`plot.sankey`](sankey.md) | Who moves from one category to the next, visit by visit |
| [Flow, sets and gaps](../../guide/figures/flow.md) | The guide to it |

## Parameters

`data`
:   The table of the patients, from pandas or Polars, with one row for each patient. `by=` names the
    column with the groups. A patient with an empty group was not randomized, and counts as
    excluded.

    With [`ts.subject_data`](../subject_data.md) you leave `data`, `id=` and `by=` out.

`assessed`
:   How many people were asked or examined before the groups were made, `assessed=306`. You need it
    only if they are not all in your table. If you also write `excluded=`, the numbers must add up.

`excluded`
:   Why people were not randomized.

    - Numbers, if your table holds only randomized patients:
      `excluded={"Declined": 16, "Too ill": 5}`.
    - A column with the reason, if the others are in your table too: `excluded="why_excluded"`.
      Every form of `stopped=` works as well.

    If you leave out `assessed=` and `excluded=`, and everybody has a group, the figure starts with
    the groups.

`received`
:   Who got the treatment, as a condition: `received={"SAFFL": "Y"}`. The box of each group then has
    two more lines: who received it, and who did not. If you leave it out, the box has only the
    number of the group.

`not_received`
:   Why some did not get the treatment. It is written in the same ways as `stopped=`, for example
    `not_received="why_not"`.

    Without `received=`, everybody else counts as treated. With both, the reasons must be for those
    who did not get it.

`lost`
:   Who was lost to follow-up. These are patients who did not come back, and nobody knows why.
    Usually it is a condition: `lost={"DCSREAS": "Lost to follow-up"}`. Every form of `stopped=`
    works.

    A patient who is in `lost=` and in `stopped=` is counted once, in `lost=`.

`stopped`
:   Who stopped the treatment, and why. There are five ways to write it. They also work for
    `excluded=`, `not_received=`, `lost=` and `left_out=`.

    - A column with the reason, empty for all others: `stopped="DCSREAS"`.
    - A condition, if you have no reason: `stopped={"EOSSTT": "DISCONTINUED"}`.
    - Your own text for each reason, then its condition:
      `stopped={"Own wish": {"DCSREAS": "Withdrawal by subject"}}`.
    - A column and a choice of rows:
      `stopped={"value": "DCSREAS", "where": {"EOSSTT": "DISCONTINUED"}}`. If a chosen patient has
      an empty reason, the line is "Reason not recorded".
    - A column of another table: `stopped={"data": ends, "value": "reason"}`. `"where"` chooses its
      rows. `"id"` names the patient there, if that column has another name.

    The most frequent reason stands first, and "Other" last. A patient can have one reason only. Two
    reasons stop the figure with a message.

`analyzed`
:   Who is in the analysis.

    - One analysis, as a condition: `analyzed={"EFFFL": "Y"}`.
    - Several, each with its name:
      `analyzed={"Efficacy": {"EFFFL": "Y"}, "Safety": {"SAFFL": "Y"}}`.

    The box also counts those who were left out. If you leave out `analyzed=` and `left_out=`, there
    is no such box.

`left_out`
:   Why some are not in the analysis. It is written in the same ways as `stopped=`. It works only
    with one analysis. Without `analyzed=`, everybody else counts as analyzed.

`texts`
:   Your own words for the texts of the figure. The text of the figure stands first and yours
    second: `texts={"Randomized": "Randomised"}`. These texts can be changed:

    - The names of the stages at the left: `"Enrollment"`, `"Allocation"`, `"Follow-up"`,
      `"Analysis"`.
    - Before the groups: `"Assessed for eligibility"`, `"Excluded"`, `"Randomized"`.
    - In the boxes of the groups: `"Allocated to"`, `"Received it"`, `"Did not receive it"`,
      `"Lost to follow-up"`, `"Stopped treatment"`, `"Analyzed"`, `"Left out of the analysis"`,
      `"Reason not recorded"`.

    The names of groups and reasons come from your data. Change them with `levels=`.

## Examples

CONSORT is the rule for reports of randomized trials, and it asks for this figure. `adsl` is from a
public CDISC study and has one row for each patient. `TRT01P` is the planned treatment.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
trial = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
```

### Only the groups

Every patient of `adsl` was randomized, and stands in one box:

```python
trial.plot.flow()
```

Without `ts.subject_data`, name the table and its columns in the call:

```python
ts.plot.flow(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
```

### `assessed=`, `excluded=`: before the groups

`adsl` holds only randomized patients. So write how many were assessed, and why the others were
excluded:

```python
trial.plot.flow(assessed=306, excluded={"Did not pass the screening": 52})
```

If you know only the first number, leave the reasons out:

```python
trial.plot.flow(assessed=306)
```

### `excluded=`: a column with the reason

This small made-up table also holds the people who were not randomized. Their `group` is empty:

```python
small = pd.DataFrame({
    "patient": range(1, 41),
    "group": ["Placebo"] * 15 + ["New drug"] * 15 + [None] * 10,
    "why_excluded": [None] * 30 + ["Declined"] * 6 + ["Too ill"] * 4,
    "treated": ["yes"] * 14 + ["no"] + ["yes"] * 13 + ["no"] * 2 + [None] * 10,
    "why_not": [None] * 14 + ["Declined"] + [None] * 13 + ["Too ill"] * 2 + [None] * 10,
})
order = {"group": ["Placebo", "New drug"]}
ts.plot.flow(small, id="patient", by="group", levels=order, excluded="why_excluded")
```

### `received=`, `not_received=`: who got the treatment

In this study everybody got at least one dose. `SAFFL` is "Y" for them:

```python
trial.plot.flow(received={"SAFFL": "Y"})
```

`not_received=` tells why some did not get it:

```python
ts.plot.flow(
    small,
    id="patient",
    by="group",
    levels=order,
    received={"treated": "yes"},
    not_received="why_not",
)
```

### `stopped=`: who stopped, and why

A column with the reason. It is empty for patients who did not stop:

```python
trial.plot.flow(stopped="DCSREAS")
```

Only who it was, without a reason:

```python
trial.plot.flow(stopped={"EOSSTT": "DISCONTINUED"})
```

A text of your own for each reason. A list joins several values:

```python
trial.plot.flow(
    stopped={
        "Adverse event or death": {"DCSREAS": ["Adverse event", "Death"]},
        "Own wish": {"DCSREAS": "Withdrawal by subject"},
        "Lost to follow-up": {"DCSREAS": "Lost to follow-up"},
        "Other reasons": {
            "DCSREAS": [
                "Lack of efficacy",
                "Physician decision",
                "Protocol violation",
                "Study terminated by sponsor",
            ]
        },
    }
)
```

A column of another table. `"where"` chooses its rows:

```python
ends = pd.DataFrame({
    "patient": [3, 9, 17, 21, 28],
    "stage": ["Treatment"] * 4 + ["Follow-up"],
    "reason": ["Moved away"] + ["Adverse event"] * 3 + ["Declined"],
})
ts.plot.flow(
    small,
    id="patient",
    by="group",
    levels=order,
    stopped={"data": ends, "value": "reason", "where": {"stage": "Treatment"}},
)
```

### `lost=`: lost to follow-up

These patients get their own line. They are then not counted again under "Stopped treatment":

```python
trial.plot.flow(lost={"DCSREAS": "Lost to follow-up"}, stopped="DCSREAS")
```

### `analyzed=`, `left_out=`: who is in the analysis

`EFFFL` is "Y" for the patients in the analysis of efficacy:

```python
trial.plot.flow(analyzed={"EFFFL": "Y"})
```

`left_out=` gives the reason. It is written in the same ways as `stopped=`:

```python
trial.plot.flow(
    analyzed={"EFFFL": "Y"},
    left_out={"No memory score after the start": {"EFFFL": "N"}},
)
```

Several analyses, each with its name:

```python
trial.plot.flow(analyzed={"Efficacy": {"EFFFL": "Y"}, "Safety": {"SAFFL": "Y"}})
```

### The whole figure

All stages together, as a report of a trial shows them:

```python
trial.plot.flow(
    assessed=306,
    excluded={"Did not pass the screening": 52},
    received={"SAFFL": "Y"},
    lost={"DCSREAS": "Lost to follow-up"},
    stopped="DCSREAS",
    analyzed={"EFFFL": "Y"},
    left_out={"No memory score after the start": {"EFFFL": "N"}},
)
```

### `texts=`: your own words

The text of the figure stands first, and yours second. This also works for another language:

```python
trial.plot.flow(
    received={"SAFFL": "Y"},
    analyzed={"EFFFL": "Y"},
    texts={
        "Randomized": "Randomised",
        "Allocated to": "Planned for",
        "Received it": "Got at least one dose",
        "Did not receive it": "Got no dose",
        "Left out of the analysis": "No score after the start",
    },
)
```

### `size=`: wider or higher

A higher figure gets longer arrows. Width and height are in inches:

```python
trial.plot.flow(received={"SAFFL": "Y"}, size=(7.2, 3))
```

### The numbers in the boxes

`.numbers` has one row for each line of text in the figure:

```python
figure = trial.plot.flow(stopped="DCSREAS")
figure.numbers.head(8)
```

[All words that figures share](index.md#words-of-all-figures)

### When something is wrong

The counts must add up. Here 306 were assessed and 254 randomized, so 52 were excluded and not 50:

```{.python .error}
trial.plot.flow(assessed=306, excluded={"Did not pass the screening": 50})
```

Without groups there is nothing to divide:

```{.python .error}
ts.plot.flow(adsl, id="USUBJID")
```
