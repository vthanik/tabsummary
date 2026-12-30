# Adverse events and other events

Use `counts` when a subject can have several rows: adverse events, medications, diagnoses or injuries.
It counts **subjects**, not rows. A subject with three headaches is counted once in the row
`Headache`.

| Term | Meaning |
|---|---|
| Event | One row of the data, for example one headache of one subject |
| Preferred term | The standard name of the event, for example `Headache` |
| System organ class | The group of terms it belongs to, for example `Nervous system disorders` |
| Severity | Mild, moderate or severe |

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]  # only events after the first dose

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
terms = {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"}
```

All examples below use `safety` and `terms`. The treatment comes from `adsl`, also for the events. To
use other columns, other groups or another subject identifier, see [Change the columns, the groups or
the names](subjects.md#change-the-columns-the-groups-or-the-names).

## Create an overview table

Each row of the overview is a condition. An empty condition, `{}`, means any event:

```python
safety.counts(adae, flags={
    "Any adverse event": {},
    "Serious": {"AESER": "Y"},
    "Related to study drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
    "Severe": {"AESEV": "SEVERE"},
    "Fatal": {"AEOUT": "FATAL"},
})
```

`None` stands for a missing value. Here an event with a missing relationship counts as related, which is
the conservative choice. Leave `None` out to count only the recorded values.

## List preferred terms by class

Name two columns, the system organ class first:

```python
safety.counts(adae, terms, top_rows={"Any adverse event": "any"})
```

`top_rows` adds rows above the list. `"any"` counts subjects with at least one event, `"events"` counts
all events, and `"none"` counts subjects without an event.

## Count medications, medical history and protocol deviations

Other events work in the same way. Name the group first, then its members. Medications by class:

```python
adcm = pd.read_csv("data/adcm.csv")
drugs = {"CMCLAS": "Medication class", "CMDECOD": "Medication"}
safety.counts(adcm, drugs, top_rows={"Any medication": "any"}, at_least="8%")
```

The diseases before the study:

```python
admh = pd.read_csv("data/admh.csv")
history = {"MHBODSYS": "System organ class", "MHDECOD": "Disease"}
safety.counts(admh, history, top_rows={"Any disease": "any"}, at_least="15%")
```

Protocol deviations:

```python
addv = pd.read_csv("data/addv.csv")
deviations = {"DVCAT": "Category", "DVTERM": "Deviation"}
safety.counts(addv, deviations, top_rows={"Any deviation": "any"})
```

## Show only frequent events

```python
safety.counts(adae, terms, at_least="10%")
```

A row is shown if the percentage reaches 10% in at least one group. A whole number is a count:
`at_least=5` means five subjects.

`others` combines the rare events of each class in one row, and the rare classes in one more row at the
end. A subject with two of them is counted once in the row:

```python
safety.counts(adae, terms, at_least="10%", others="Any other event")
```

## Sort the rows by descending frequency

By default, the rows with the most subjects in all groups together come first. The system organ classes
are sorted by this total, and so are the terms within each class. `total=True` shows the total:

```python
safety.counts(adae, terms, at_least="10%", total=True)
```

Keep the classes in descending order, and sort the terms alphabetically within each class:

```python
safety.counts(
    adae,
    terms,
    at_least="10%",
    total=True,
    sort={"AEBODSYS": "subjects", "AEDECOD": "alphabet"},
)
```

Sort both the classes and the terms alphabetically:

```python
safety.counts(adcm, drugs, at_least="8%", total=True, sort="alphabet")
```

All orders:

| `sort` | Order |
|---|---|
| `"subjects"` | Number of subjects in all groups together, largest first. The default |
| `"events"` | Number of events, largest first |
| `"alphabet"` | Alphabetical |
| `"effect"` | Difference or ratio of the first comparison, largest first. Requires `.compare()` |
| The name of one of your groups, for example `"High Dose"` | Number of subjects in this group, largest first |
| The name of a numeric column of your data, for example `"ASOCN"` | The number in this column, smallest first |
| A list of these, for example `["High Dose", "events"]` | The first rule. Ties are sorted by the second, here by the number of events |
| A dictionary, for example `{"AEBODSYS": "alphabet", "AEDECOD": "High Dose"}` | A separate order for each column |

```python
safety.counts(
    adae,
    terms,
    at_least="10%",
    sort={"AEBODSYS": "alphabet", "AEDECOD": ["High Dose", "events"]},
)
```

`ascending` turns an order round, as in pandas: `True` puts the smallest number first, and `False` sorts names
from Z to A. Here, the medication classes with the fewest subjects in the high dose group come first:

```python
safety.counts(
    adcm, {"CMCLAS": "Medication class"}, sort="High Dose", ascending=True
)
```

With a list in `sort`, `ascending` is a list too, for example `[False, True]`. With a dictionary, it is a
dictionary, for example `{"AEBODSYS": False}`. The rows for missing values and for `others` stay at the bottom.

If your data have a numeric column with the standard order of the system organ classes, for example
`ASOCN`, sort the classes by it: `sort={"AEBODSYS": "ASOCN"}`.

## Count subjects and events

In the same cell:

```python
safety.counts(adae, {"AEDECOD": "Preferred term"}, at_least="12%").stats(
    categories="n (%) [events]"
)
```

In separate columns:

```python
safety.counts(adae, {"AEDECOD": "Preferred term"}, at_least="12%", across="stats").stats(
    categories=["n (%)", "events"]
)
```

## Show the maximum severity

`highest` counts each subject once, at the maximum severity. List the levels from lowest to highest in
`levels`, because the order cannot be derived from the text:

```python
severity = {"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}}
safety.counts(
    adae,
    {"AEDECOD": "Preferred term", "AESEV": "Severity"},
    highest="AESEV",
    levels=severity,
    top_rows={"Any adverse event": "any"},
    at_least="15%",
)
```

The three severity rows add up to the row of the preferred term. `lowest` uses the minimum instead.

## Show the levels in columns

```python
safety.counts(
    adae,
    {"AEDECOD": "Preferred term", "AEREL": "Related"},
    highest="AEREL",
    across="levels",
    at_least="10%",
    levels={"AEREL": {
        "Not related": ["NONE", "REMOTE"],
        "Related": ["POSSIBLE", "PROBABLE", None],
    }},
)
```

## Select rows with your own rule

`keep` is a function for rules that `at_least` cannot express. This example keeps the terms that are more
frequent with the high dose than with placebo by at least 8 percentage points. If a call has both, a row
must meet both:

```python
safety.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    at_least="10%",
    keep=lambda row: row.percent["High Dose"] - row.percent["Placebo"] >= 8,
)
```

The function receives a row with `label`, `n`, `percent` and `events`. The last three hold one number
for each group.

## Events that only some subjects can have

Only men can have a prostate disorder. One of 86 subjects on placebo had one, which is 1.2%. But only 33
of them are men, so the right percentage is 1 of 33, or 3.0%. In `at_risk`, give the name of the row, and
then the condition for the subjects who can have the event:

```python
safety.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    where={"AEDECOD": ["Benign prostatic hyperplasia", "Pruritus"]},
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
).stats(categories="n/N (%)")
```

This row now counts only men. All other rows and N in the heading stay as they are. If a woman in the
data had this event, she would not be counted, and a warning would say so.

## Use another denominator

`percent_of="any event"` uses the subjects with at least one event as the denominator:

```python
safety.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    percent_of="any event",
    top_rows={"Any adverse event": "any"},
    at_least="15%",
)
```

The row `Any adverse event` still uses all subjects in the group.

`percent_of` can also name a column. The denominator is then the number of subjects with the same value
in this column. See the next section for an example.

## Show each visit or subgroup

`within` creates a section for each value of a column. With a column of the subjects, such as `SEX`, the
denominator is the number of women or men in the group. The first row of each section shows this N:

```python
safety.counts(admh, {"MHDECOD": "Disease"}, within="SEX", at_least="20%")
```

For a page of its own for each subgroup, or several subgroups in one table, see
[Subgroups](subgroups.md). To see the subgroups side by side, name both columns in `by`:

```python
safety.counts(
    adae, {"AEDECOD": "Preferred term"}, by=["TRT01A", "SEX"], at_least="20%"
)
```

Laboratory results have one row per test and visit. Name both columns in `within`, here `PARAM` for the
test and `AVISIT` for the visit:

```python
adlb = pd.read_csv("data/adlb.csv")
safety.counts(
    adlb,
    flags={"Above the normal range": {"ANRIND": "HIGH"}},
    within=["PARAM", "AVISIT"],
    percent_of=["PARAM", "AVISIT"],
    where={"PARAMCD": ["ALT", "CREAT"], "AVISITN": ">1"},
).stats(categories="n/N (%)")
```

With the same two columns in `percent_of`, the denominator is the number of subjects with a result of
this test at this visit. Without `percent_of`, the denominator is the whole group, including the
subjects who have left the study.

## Compare with placebo

```python
(
    safety.counts(adae, {"AEDECOD": "Preferred term"}, at_least="10%")
    .compare("Placebo")
    .p_values("fisher")
)
```

[More about comparisons](compare.md). With many terms, some p-values are small by chance alone.

## Adjust for exposure time

A subject treated for a year has more time to develop an adverse event than one who discontinues after a
week. The exposure-adjusted incidence rate accounts for this: the number of subjects with an event,
divided by the total time at risk.

```python
rates = safety.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    time_at_risk="TRTDURD",
    until="ASTDY",
    time_unit="days",
    per=100,
    at_least="12%",
).stats(["n", "rate (ci)"])
rates
```

| Parameter | Value |
|---|---|
| `time_at_risk` | The column with the duration of exposure of each subject |
| `until` | The column with the day of the event. A subject is no longer at risk after the first event |
| `time_unit` | The unit of these columns: `"days"`, `"weeks"`, `"months"`, `"years"` |
| `per` | The number of patient-years of the rate: `per=100` gives a rate per 100 patient-years |

### Compare two rates

A rate ratio of 2 means that subjects have a first event at twice the rate in the same amount of time.

```python
rates.stats("rate (ci)").precision(rate=".0f").compare(
    "Placebo", "rate ratio (ci)", groups=["High Dose"]
)
```

### Count all events

`event rate` counts all events, including repeated events in the same subject. It does not need `until`,
because subjects remain at risk after an event.

```python
safety.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    time_at_risk="TRTDURD",
    time_unit="days",
    at_least="12%",
).stats(["events", "event rate (ci)"])
```

## Use it for an article

The same function works for any type of event. This example has 220 injuries of 240 players:

```python
players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv")

ts.counts(
    injuries,
    {"body_part": "Injured part"},
    by="sport",
    id="player",
    out_of=players,
    top_rows={"Any injury": "any", "Number of injuries": "events"},
)
```

`out_of` is the data set with all participants. It is required because players without an injury have no
row in the injury data. Without it, the call raises an error:

```{.python .error}
ts.counts(injuries, {"body_part": "Injured part"}, id="player")
```

## Parameters

All parameters: [`ts.counts`](../reference/counts.md).
