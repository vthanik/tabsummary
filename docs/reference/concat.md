{{signature}}

`ts.concat` puts small tables below each other and makes one table of them. Above each one stands a line with your
text. You need it only if one line stands above **several** steps:

| Your table | You write |
|---|---|
| One step below each line, for example first the study status and then the reason for leaving | One `safety.table()`, and `label=` in each step. You do not need `ts.concat` |
| One step with other data | `data=` in this step. You do not need `ts.concat` |
| Several steps below one line | `ts.concat({"Baseline": table1, "End of study": table2})` |
| Several steps with other data | `ts.concat`, and each small table starts with its own `safety.table(data)` |

## See also

| | |
|---|---|
| [`table`](table.md) | Start a small table |
| [`Table.add_count`](table/add_count.md), [`Table.add_summary`](table/add_summary.md) | Add its rows |
| [Several blocks in one table](../guide/combine.md) | User guide, also for several tables in one file |

## Parameters

`tables`
:   The small tables, in the order in which they print.

    - A dictionary: first the text above the table, then the table, for example
      `{"Baseline": table1, "Adverse events": table2}`. An empty text, `""`, prints no line.
    - A list without texts, for example `[table1, table2]`.

    Each small table has at least one step that adds rows. All of them need the same subjects, the same columns
    and, if their study has one, the same `.theme()`. If not, the program stops and names the table that differs.

    Write each text only once. If a dictionary has the same text twice, Python keeps the last table and says nothing.

## Examples

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    labels={
        "AGE": "Age (years)",
        "SEX": "Sex",
        "AEDECOD": "Preferred term",
        "AVAL": "Blood pressure",
    },
)
stopped = {"EOSSTT": "DISCONTINUED"}
```

### Two tables with a dictionary

Make two small tables, as you always do. Then write the text above each of them:

```python
baseline = safety.table().add_summary("AGE", stats="mean (sd)").add_count("SEX")
end = (
    safety.table()
    .add_count("EOSSTT", label="Study status")
    .add_count("DCSREAS", label="Reason for leaving", where=stopped)
)
ts.concat({"Baseline": baseline, "End of study": end})
```

### The same data: write the start once

Both tables above begin with `safety.table()`. Give this start a name, here `table`, and begin each small table with it.
Words such as `levels=` and `total=` then stand in one place:

```python
table = safety.table(total="All", levels={"SEX": {"Women": "F", "Men": "M"}})
ts.concat({
    "Baseline": table.add_summary("AGE", stats="mean (sd)").add_count("SEX"),
    "End of study": table
        .add_count("EOSSTT", label="Study status")
        .add_count("DCSREAS", label="Reason for leaving", where=stopped),
})
```

A step never changes the table before it. So `table` still has no rows after the first line, and the second one starts
from the beginning.

### Different data

Each small table takes its own data and its own `where=`. N is the same in all of them, because it comes from `safety`:

```python
both = ts.concat({
    "Baseline": safety.table()
        .add_summary("AGE", stats="mean (sd)")
        .add_count("SEX"),
    "Systolic blood pressure at week 24 (mmHg)": safety.table(
        advs, where={"PARAMCD": "SYSBP", "AVISIT": "Week 24"}
    ).add_summary("AVAL", label=False, stats=["n", "mean (sd)"]),
    "Adverse events": safety.table(adae, where={"TRTEMFL": "Y"})
        .add_count(rows="Any adverse event")
        .add_count("AEDECOD", at_least="15%"),
})
both
```

### Title, footnotes and files

They belong to the whole table. Write them once, after `ts.concat(...)`. The look and the comparisons stand there too:

```python
(
    both.add_comparison("p-value")
    .title("Table 1", "Baseline, blood pressure and adverse events")
    .add_footnote("Adverse events that began after the first dose.")
    .save("table-1.pdf", "table-1.docx")
)
```

### A list: no text above the tables

Without texts, write the tables in square brackets:

```python
ts.concat([
    safety.table().add_count("SEX"),
    safety.table(adae).add_count(rows="Any adverse event"),
])
```

If only one of them has no text, stay with the dictionary and give it an empty one:

```python
ts.concat({
    "": safety.table().add_count("SEX"),
    "Adverse events": safety.table(adae).add_count(
        rows={"Any": {}, "Serious": {"AESER": "Y"}}
    ),
})
```

### When `label=` is enough

Here one step stands below each line, and both steps use the same data. So `label=` in the steps prints the two lines,
and `ts.concat` is not needed:

```python
(
    safety.table()
    .add_count("EOSSTT", label="Study status")
    .add_count("DCSREAS", label="Reason for leaving", where=stopped)
)
```

[More about `label=`](table/add_count.md#label-the-line-above-the-rows)

### Errors

One table has other subjects, so its numbers belong to another N:

```{.python .error}
women = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SEX": "F"})
ts.concat({
    "All": safety.table().add_count("RACE"),
    "Women": women.table().add_count("RACE"),
})
```

One table has a column more:

```{.python .error}
ts.concat({
    "Baseline": safety.table(total=True).add_count("SEX"),
    "Adverse events": safety.table(adae).add_count(rows="Any adverse event"),
})
```

A small table has a title:

```{.python .error}
ts.concat({"Baseline": safety.table().add_count("SEX").title("Table 1")})
```

More rows after it. They need a small table of their own:

```{.python .error}
ts.concat({"Baseline": safety.table().add_count("SEX")}).add_count("RACE")
```
