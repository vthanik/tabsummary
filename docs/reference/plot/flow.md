{{signature}}

## See also

| | |
|---|---|
| [`summary`](../summary.md) | Descriptive statistics of the subjects |
| [`plot.sankey`](sankey.md) | Changes between categories from visit to visit |
| [Patient flow, overlap and missing data](../../guide/figures/flow.md) | User guide |

## Parameters

`data`
:   Data frame with one row for each subject. `by` names the column with the groups. A subject
    without a group was not randomized and counts as excluded. After
    [`ts.subject_data`](../subject_data.md), leave out `data`, `id` and `by`.

`excluded`
:   Why subjects were not randomized.

    - If the data contain only randomized subjects: a dictionary with your own reasons and their
      numbers, for example `excluded={"Declined": 16, "Too ill": 5}`.
    - If the data contain the others too: a column with the reason, for example
      `excluded="why_excluded"`, or any other form of `stopped`.

    If you leave out `assessed` and `excluded`, and every subject has a group, the figure starts
    with the groups.

`assessed`
:   Number of subjects assessed for eligibility: `assessed=306`. Needed only if the data do not
    contain all of them. Together with `excluded`, the numbers must add up.

`received`
:   Condition for the subjects who received the treatment, for example `received={"SAFFL": "Y"}`. The box
    of each group then shows how many received it and how many did not.

`not_received`
:   Why subjects did not receive the treatment, written in the forms of `stopped`, for example
    `not_received="why_not"`, a column with the reason. Without `received`, all other subjects count
    as treated. With both, the two must agree.

`lost`
:   Subjects lost to follow-up, usually a condition, for example `lost={"DCSREAS": "Lost to
    follow-up"}`, where `DCSREAS` is the reason for stopping. All forms of `stopped` work. A subject in
    both `lost` and `stopped` is counted in `lost`.

`stopped`
:   Subjects who discontinued, and why. `excluded`, `not_received`, `lost` and `left_out` accept the
    same forms.

    - A column with the reason, empty for all others, for example `stopped="DCSREAS"`. If the column
      also has a value such as `Completed`, select the rows with a condition, as below. Otherwise
      these subjects count too.
    - A condition, without a reason, for example `stopped={"EOSSTT": "DISCONTINUED"}`, where `EOSSTT` is
      the status at the end of the study.
    - Your own text for each reason, with its condition, for example `stopped={"Withdrew consent":
      {"DCSREAS": "Withdrawal by subject"}}`.
    - A column and a condition that selects rows, for example `stopped={"value": "DCSREAS", "where":
      {"EOSSTT": "DISCONTINUED"}}`. An empty reason is shown as `Reason not recorded`.
    - A column of another data frame, for example `stopped={"data": ends, "value": "reason"}`. `"where"`
      selects its rows, and `"id"` names its subject column if it differs.

    The most frequent reason comes first, `Other` last. Two reasons for one subject raise an error.

`analyzed`
:   Condition for the subjects in the analysis. The box also counts those who were excluded.

    - One analysis, for example `analyzed={"EFFFL": "Y"}`.
    - Several analyses, each with a name, for example `analyzed={"Efficacy": {"EFFFL": "Y"}, "Safety":
      {"SAFFL": "Y"}}`.

    If you leave out `analyzed` and `left_out`, there is no such box.

`left_out`
:   Why subjects are not in the analysis, written in the forms of `stopped`. Only for a single
    analysis. Without `analyzed`, all other subjects count as analyzed.

`texts`
:   Replaces texts of the figure: `texts={"Randomized": "Randomised"}`. The key is the original
    text, one of:

    - Stages at the left: `"Enrollment"`, `"Allocation"`, `"Follow-up"`, `"Analysis"`.
    - Before randomization: `"Assessed for eligibility"`, `"Excluded"`, `"Randomized"`.
    - In the boxes of the groups: `"Allocated to"`, `"Received it"`, `"Did not receive it"`, `"Lost
      to follow-up"`, `"Stopped treatment"`, `"Analyzed"`, `"Left out of the analysis"`, `"Reason
      not recorded"`.

    To rename groups and reasons, use `levels`.

## Examples

CONSORT is the guideline for reports of randomized trials, and it requires this figure. `adsl`
comes from a public CDISC study and has one row for each subject. `TRT01P` is the planned
treatment.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
trial = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
```

### Allocation only

All subjects of `adsl` were randomized. Each one is counted in one group:

```python
trial.plot.flow()
```

Without `ts.subject_data`, pass the data frame and its columns:

```python
ts.plot.flow(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
```

### `assessed=`, `excluded=`: enrollment

`adsl` contains only randomized subjects. State how many were assessed, and why the others were
excluded:

```python
trial.plot.flow(assessed=306, excluded={"Did not pass the screening": 52})
```

The number assessed is enough. The reasons are optional:

```python
trial.plot.flow(assessed=306)
```

### `excluded=`: a column with the reason

This small simulated data frame also contains the subjects who were not randomized. Their
`group` is empty:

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

### `received=`, `not_received=`: treatment received

In this study, all subjects received at least one dose. `SAFFL` is `Y` for them:

```python
trial.plot.flow(received={"SAFFL": "Y"})
```

`not_received` shows the reasons why some subjects did not receive the treatment:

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

### `stopped=`: discontinuation

A column with the reason. It is empty for subjects who did not stop:

```python
trial.plot.flow(stopped="DCSREAS")
```

Many data frames also have a value for the subjects who finished. Without a condition, they would
count as stopped. `"where"` leaves them out:

```python
finished = adsl.assign(reason=adsl["DCSREAS"].fillna("Completed"))
ts.plot.flow(
    finished,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
    stopped={"value": "reason", "where": {"EOSSTT": "DISCONTINUED"}},
)
```

A condition counts the subjects, without a reason:

```python
trial.plot.flow(stopped={"EOSSTT": "DISCONTINUED"})
```

A dictionary sets your own text for each reason. A list combines several values:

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

A column of another data frame. `"where"` selects its rows:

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

These subjects have their own line and are not counted again under `Stopped treatment`:

```python
trial.plot.flow(lost={"DCSREAS": "Lost to follow-up"}, stopped="DCSREAS")
```

### `analyzed=`, `left_out=`: the analysis set

`EFFFL` is `Y` for the subjects in the efficacy analysis:

```python
trial.plot.flow(analyzed={"EFFFL": "Y"})
```

`left_out` shows the reasons. It accepts the same values as `stopped`:

```python
trial.plot.flow(
    analyzed={"EFFFL": "Y"},
    left_out={"No cognitive score after baseline": {"EFFFL": "N"}},
)
```

Several analyses, each with its name:

```python
trial.plot.flow(analyzed={"Efficacy": {"EFFFL": "Y"}, "Safety": {"SAFFL": "Y"}})
```

### The whole figure

All stages together, as in the report of a trial:

```python
trial.plot.flow(
    assessed=306,
    excluded={"Did not pass the screening": 52},
    received={"SAFFL": "Y"},
    lost={"DCSREAS": "Lost to follow-up"},
    stopped="DCSREAS",
    analyzed={"EFFFL": "Y"},
    left_out={"No cognitive score after baseline": {"EFFFL": "N"}},
)
```

### `texts=`: change the texts

The keys are the texts of the figure, and the values are your own. You can also use this to
translate the figure:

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

### `size=`: the size of the figure

The arrows become longer in a taller figure. Width and height are in inches:

```python
trial.plot.flow(received={"SAFFL": "Y"}, size=(7.2, 3))
```

### Get the numbers

`.numbers` has one row for each line of text in the figure:

```python
figure = trial.plot.flow(stopped="DCSREAS")
figure.numbers.head(8)
```

[Shared parameters of all figures](index.md#shared-parameters)

### Errors

The numbers must add up. Here, 306 subjects were assessed and 254 randomized, so 52 were
excluded, not 50:

```{.python .error}
trial.plot.flow(assessed=306, excluded={"Did not pass the screening": 50})
```

The figure requires groups:

```{.python .error}
ts.plot.flow(adsl, id="USUBJID")
```
