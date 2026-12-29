# Adverse events and other events

Use `counts` when a person can have many rows: adverse events, medicines, diagnoses, injuries.
It counts **people**, not rows. Somebody with three headaches counts once in the line
"Headache".

| Word | What it means |
|---|---|
| Event | One row of the table: one headache of one person |
| Term | The name of the event, for example "Headache" |
| Class | The part of the body it belongs to, for example "Nervous system disorders" |
| Severity | How bad it was: mild, moderate, severe |

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adae = adae[adae["TRTEMFL"] == "Y"]  # only events after the first dose

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
terms = {"AEBODSYS": "Class", "AEDECOD": "Term"}
```

`safety` and `terms` are used in every example below. The treatment comes from `adsl`, also for the
events. [Other columns, other groups, another name for the
patient](subjects.md#change-the-columns-the-groups-or-the-names).

## Answer one question in each line

The overview table. Each line is a condition. `{}` means any event at all:

```python
safety.counts(adae, flags={
    "Any adverse event": {},
    "Serious": {"AESER": "Y"},
    "Related to the drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
    "Severe": {"AESEV": "SEVERE"},
    "Died of it": {"AEOUT": "FATAL"},
})
```

`None` means that the cell is empty. Here a missing answer counts as related, which is the
careful choice in a trial. Leave `None` out if you do not want that.

## List the terms below their class

Two columns, the wider one first:

```python
safety.counts(adae, terms, top_rows={"Any adverse event": "any"})
```

`top_rows=` adds lines above the list. `"any"` counts people with at least one event, `"events"`
counts all events, and `"none"` counts people without any.

## Show only the frequent ones

```python
safety.counts(adae, terms, at_least="10%")
```

A line stays if at least one group reaches 10%. A whole number works too: `at_least=5` means five
people.

`others=` puts all rare ones into one line. A person with two of them counts once:

```python
safety.counts(adae, terms, at_least="10%", others="Any other event")
```

## Choose the order

If you write nothing, the most frequent stands first, counted over all groups.

| `sort=` | What stands first |
|---|---|
| `"High Dose"` | Most people in this group |
| `"events"` | Most events |
| `"alphabet"` | From A to Z |
| `["High Dose", "events"]` | Most people in this group. If two are equal, most events |
| `{"AEBODSYS": "alphabet", "AEDECOD": "High Dose"}` | Another order for each column |

```python
safety.counts(
    adae,
    terms,
    at_least="10%",
    sort={"AEBODSYS": "alphabet", "AEDECOD": ["High Dose", "events"]},
)
```

A number column of your data works too, for example the usual order of the classes:
`sort={"AEBODSYS": "ASOCN"}`.

## Count people and events

In one cell:

```python
safety.counts(adae, {"AEDECOD": "Term"}, at_least="12%").stats(
    categories="n (%) [events]"
)
```

Or beside each other:

```python
safety.counts(adae, {"AEDECOD": "Term"}, at_least="12%", across="stats").stats(
    categories=["n (%)", "events"]
)
```

## Show the worst severity

`highest=` counts each person once, at the worst level. Write the order from the lowest to the
highest, because the package cannot know it from the words:

```python
severity = {"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}}
safety.counts(
    adae,
    {"AEDECOD": "Term", "AESEV": "Severity"},
    highest="AESEV",
    levels=severity,
    top_rows={"Any adverse event": "any"},
    at_least="15%",
)
```

The three lines add up to the line above them. `lowest=` takes the least instead.

## Put the levels beside each other

```python
safety.counts(
    adae,
    {"AEDECOD": "Term", "AEREL": "Related"},
    highest="AEREL",
    across="levels",
    at_least="10%",
    levels={"AEREL": {
        "Not related": ["NONE", "REMOTE"],
        "Related": ["POSSIBLE", "PROBABLE", None],
    }},
)
```

## Write your own rule for the lines

`keep=` is a small function, for when `at_least=` is not enough. Here: more often with the high dose
than with placebo, by at least 8 percentage points. Both words can stand in one call. A line then
needs both: enough people, and your rule.

```python
safety.counts(
    adae,
    {"AEDECOD": "Term"},
    at_least="10%",
    keep=lambda row: row.percent["High Dose"] - row.percent["Placebo"] >= 8,
)
```

A line has `label`, `n`, `percent` and `events`. The last three hold a number for each group.

## Count only those who can have it

A prostate problem is a problem of men. With all people as 100% the percent is too small.
`at_risk=` names who belongs to the 100% of a line:

```python
safety.counts(
    adae,
    {"AEDECOD": "Term"},
    where={"AEDECOD": ["Benign prostatic hyperplasia", "Pruritus"]},
    at_risk={"Benign prostatic hyperplasia": {"SEX": "M"}},
).stats(categories="n/N (%)")
```

## Take another 100%

`percent_of="any event"` divides by the people with at least one event:

```python
safety.counts(
    adae,
    {"AEDECOD": "Term"},
    percent_of="any event",
    top_rows={"Any adverse event": "any"},
    at_least="15%",
)
```

The line "Any adverse event" keeps the whole group as its 100%. You can also name a column:
`percent_of="PARAM"` divides by the people who have that laboratory test.

## Compare with placebo

```python
(
    safety.counts(adae, {"AEDECOD": "Term"}, at_least="10%")
    .compare("Placebo")
    .p_values("fisher")
)
```

[More about comparing](compare.md). With many terms, some p-values are small by chance alone.

## Allow for the time people were watched

Somebody who took the drug for a year had more time for a headache than somebody who stopped
after a week. A rate allows for that: people with an event, divided by the time at risk.

```python
rates = safety.counts(
    adae,
    {"AEDECOD": "Term"},
    time_at_risk="TRTDURD",
    until="ASTDY",
    time_unit="days",
    per=100,
    at_least="12%",
).stats(["n", "rate (ci)"])
rates
```

| Word | What you write |
|---|---|
| `time_at_risk=` | The column with the days that each person was watched |
| `until=` | The column with the day of the event. After the first event a person is no longer at risk |
| `time_unit=` | What the columns count: `"days"`, `"weeks"`, `"months"`, `"years"` |
| `per=` | For how many years: `per=100` gives events for 100 patient years |

### Compare two rates

A rate ratio of 2 means: twice as many people with the event in the same time.

```python
rates.stats("rate (ci)").precision(rate=".0f").compare(
    "Placebo", "rate ratio (ci)", groups=["High Dose"]
)
```

### Count every event

`event rate` counts all events, also the second and third of a person. It needs no `until=`, because
people stay at risk after an event.

```python
safety.counts(
    adae,
    {"AEDECOD": "Term"},
    time_at_risk="TRTDURD",
    time_unit="days",
    at_least="12%",
).stats(["events", "event rate (ci)"])
```

## Use it for an article

The same words, other columns. Here 220 injuries of 240 players:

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

`out_of=` is the table with everybody. The package needs it, because players without an injury
are not in the list of injuries. If you forget it, the call stops:

```{.python .error}
ts.counts(injuries, {"body_part": "Injured part"}, id="player")
```

## Parameters

All words are on [the reference page](../reference/counts.md).
