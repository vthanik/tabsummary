{{signature}}

A table with a baseline part and a safety part takes its rows from two data frames. Each `add_part` starts such a
part, and all parts share the columns of the table and its N.

## See also

| | |
|---|---|
| [`table`](../table.md) | What stands beside each other |
| [`Table.add_count`](add_count.md), [`Table.add_summary`](add_summary.md) | Add the rows of a part |
| [Combine tables](../../guide/combine.md) | User guide |

## Parameters

`heading`
:   Text above the rows of the part, for example `add_part("Adverse events")`. All steps behind it add their rows
    here, until the next `add_part`.

`data`
:   Other records for this part, for example `data=adae`. They are joined with the subjects, as in
    [`table`](../table.md), and must have the columns that stand in `columns` and `pages` of the table.

    A part with its own data starts without the `where` and `per_subject` of the table. Default: the data of the
    table.

`id`
:   What this part counts, if it counts events and not subjects: the column with the number of the event, for example
    `id="AESEQ"`, or `id="row"` if each record is one event. 100 % are then the events of the part, and its heading
    prints their number. Default: the subjects.

`where`
:   Uses only these records in this part, for example `where={"AESER": "Y"}`. In a part with the data of the
    table, the `where` of the table applies too. With `id`, it chooses the events that are 100 %. Default: no further
    condition.

`sections`
:   Columns with a heading for each value inside this part, for example `sections="AVISIT"`. `[]` gives a part
    without the sections of the table. Default: the sections of the table.

`per_subject`
:   Chooses one value for each subject in this part, for example
    `per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]}`. Written as in [`table`](../table.md). Default: as in
    the table, or no choice if the part has its own data.

## Examples

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
```

### `data=`: rows from another data frame

```python
(
    safety.table()
    .add_part("Baseline")
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
    .add_part("Adverse events", data=adae)
    .add_count(label="Any adverse event")
    .add_count(label="Severe", where={"AESEV": "SEVERE"})
)
```

### `where=`: a condition for all rows of a part

```python
(
    safety.table(adae, labels={"AEDECOD": "Preferred term"})
    .add_part("All adverse events")
    .add_count("AEDECOD", at_least="20%", label="")
    .add_part("Severe adverse events", where={"AESEV": "SEVERE"})
    .add_count("AEDECOD", at_least=2, label="")
)
```

### Percentages of the events: `id=`

```python
(
    safety.table(adae)
    .add_part("Subjects")
    .add_count(label="Any adverse event")
    .add_count(label="Severe", where={"AESEV": "SEVERE"})
    .add_part("Adverse events", id="row")
    .add_count(label="Severe", where={"AESEV": "SEVERE"})
    .add_count(label="Related to treatment", where={"AEREL": ["POSSIBLE", "PROBABLE"]})
)
```

Each record of `adae` is one event. The N beside "Adverse events" is the number of events.

### `per_subject=`: the worst grade in one part

```python
worst = {"AESEV": ["MILD", "MODERATE", "SEVERE"]}
(
    safety.table()
    .add_part("Subjects by highest severity", data=adae, per_subject=worst)
    .add_count("AESEV", label="")
    .add_part("Number of events", data=adae)
    .add_count("AESEV", label="", stats="events")
)
```

### `sections=`: visits in one part only

```python
(
    safety.table()
    .add_part("Subjects")
    .add_summary("AGE", stats="mean (sd)")
    .add_part(
        "Alanine aminotransferase (U/L)",
        data=adlb,
        where={"PARAMCD": "ALT", "AVISIT": ["Baseline", "Week 24"]},
        sections="AVISIT",
    )
    .add_summary("AVAL", stats=["n", "mean (sd)"])
)
```

If the table has sections and one part has none, write `sections=[]`:

```python
(
    safety.table(adlb, sections="AVISIT", where={"PARAMCD": "ALT"})
    .add_part("Alanine aminotransferase (U/L)")
    .add_summary("AVAL", stats="mean (sd)")
    .add_part("Safety", data=adae, sections=[])
    .add_count(label="Any adverse event")
)
```

### Errors

The table has sections, and the data of the part do not have this column:

```{.python .error}
safety.table(adlb, sections="AVISIT").add_part("Safety", data=adae)
```

The table has a filter, and nobody says whether it is meant for the part too:

```{.python .error}
early = safety.table(adlb, where={"AVISIT": "Week 8"})
early.add_part("Vital signs", data=pd.read_csv("data/advs.csv"))
```
