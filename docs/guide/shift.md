# From one category to another

A shift table shows how people moved: normal at the start, and high later? `crosstab` counts
two categories against each other.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
later = adlb[adlb["AVISITN"] > 1]
```

`later` holds the visits after the start. In these data `BNRIND` says how the value was at the
start, and `ANRIND` how it was at the visit.

## Start against one visit

```python
safety.crosstab(
    later,
    rows={"BNRIND": "At the start"},
    columns={"ANRIND": "Week 8"},
    where={"PARAMCD": "CREAT", "AVISIT": "Week 8"},
    levels={"BNRIND": order, "ANRIND": order},
)
```

Read a line from left to right: of the people who were normal at the start, how many are
normal, low or high now?

## Start against the worst value

A person has several visits. `highest=` takes the worst one, so that each person counts once:

```python
safety.crosstab(
    later,
    rows={"BNRIND": "At the start"},
    columns={"ANRIND": "Highest later"},
    within="PARAM",
    highest="ANRIND",
    where={"PARAMCD": ["ALT", "BILI"]},
    levels={"BNRIND": order, "ANRIND": order},
)
```

`total=True` adds a line and a column with the sums.

## Say what 100% is

| You write | 100% is |
|---|---|
| nothing | All subjects of the group, also those without a value |
| `percent_of="BNRIND"` | Everybody who started in the same line |

```python
safety.crosstab(
    later,
    rows={"BNRIND": "At the start"},
    columns={"ANRIND": "Week 8"},
    where={"PARAMCD": "CREAT", "AVISIT": "Week 8"},
    percent_of="BNRIND",
    levels={"BNRIND": order, "ANRIND": order},
)
```

## Use it for an article

Two columns of any table, without groups:

```python
births = pd.read_csv("data/births.csv")
ts.crosstab(
    births,
    rows={"race": "Race"},
    columns={"low_weight": "Low birth weight"},
    percent_of="race",
)
```

## Parameters

All words are on [the reference page](../reference/crosstab.md).
