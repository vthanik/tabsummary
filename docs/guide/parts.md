---
description: The names of all parts of a table, the step that changes each one, and what the same part is called in great_tables and gt.
---

# The parts of a table

Every part of a table has a name, and the step that changes this part has the same name. This page shows where each
part stands.

```text
 title          ->                  Table 1
                         Adverse events by organ system
                    ─────────────────────────────────────────
                                           Placebo  High Dose  <- column_labels
                                           (N=86)    (N=72)
 column_labels  ->  Preferred term          n (%)     n (%)    <- stat_labels
 (row_labels=)      ─────────────────────────────────────────
 section_labels ->  Nervous system
 row_labels     ->    Dizziness            2 (2.3)  10 (13.9)  <- cells
                      Headache             3 (3.5)   5 ( 6.9)
                    ─────────────────────────────────────────
 add_footnote   ->  Safety population.
```

This program makes the table:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y", "TRT01A": ["Placebo", "High Dose"]},
    levels={"TRT01A": ["Placebo", "High Dose"]},
    labels={"AGE": "Age", "SEX": "Sex"},
)
table = (
    safety.table(
        adae,
        where={"TRTEMFL": "Y", "AEBODSYS": "Nervous system disorders"},
        sections="AEBODSYS",
        levels={"AEBODSYS": {"Nervous system": "Nervous system disorders"}},
    )
    .add_count("AEDECOD", at_least="5%", label=False)
    .column_labels(row_labels="Preferred term")
    .title("Table 1", "Adverse events by organ system")
    .add_footnote("Safety population.")
)
table
```

The package adds the other notes below the table by itself.

## What each part is

| Part | What it is | Step |
|---|---|---|
| Title | The lines above the table | [`.title()`](../reference/table/look.md#title) |
| Column labels | The texts above the numbers, such as `Placebo`, with N below them | [`.column_labels()`](../reference/table/look.md#column_labels) |
| Label of the row labels | The text above the texts at the left, here `Preferred term` | `.column_labels(row_labels="Preferred term")` |
| Section labels | The line above a group of rows, here `Nervous system` | [`.section_labels()`](../reference/table/look.md#section_labels) |
| Row labels | The texts at the left, such as `Headache` | [`.row_labels()`](../reference/table/look.md#row_labels) |
| Names of the statistics | They say what a number is, here `n (%)` | [`.stat_labels()`](#change-the-names-of-the-statistics) |
| Cells | The numbers | [`.cells()`](../reference/table/look.md#cells) |
| Footnotes | The lines below the table | [`.add_footnote()`](../reference/table/look.md#add_footnote) |

A step for a part changes how it looks or what it says. It never changes how a number is calculated. This example
changes the colors of a section and a row:

```python
table.section_labels(color="navy").cells(rows="Headache", background="#FFF2CC")
```

All steps for the look: [Change the look](style.md).

## The names in great_tables and gt

The Python package great_tables and the R package gt use other names for the same parts:

| Here | great_tables and gt | Function in great_tables |
|---|---|---|
| `title` | Header | `tab_header` |
| `column_labels` | Column labels. A label above several columns is a spanner | `cols_label`, `tab_spanner` |
| `column_labels(row_labels=)` | Stubhead | `tab_stubhead` |
| `section_labels` | Row group labels | `tab_stub(groupname_col=)` |
| `row_labels` | Stub | `tab_stub` |
| `cells` | Body | `tab_style` |
| `add_footnote` | Footnotes and source notes | `tab_footnote`, `tab_source_note` |

If you write one of their names by habit, the message says what to write here:

```{.python .error}
table.tab_spanner("Treatment")
```

## Where the names of the statistics stand

A reader has to know what a number is: a mean, a median or a count. So every number has the name of its statistic near
it. The place of this name depends on the table.

**1. Several statistics for a variable: each has a row.**

```python
safety.table().add_summary("AGE", stats=["n", "mean (sd)", "median", "min, max"])
```

**2. One statistic for each variable: its name stands after the name of the variable: `Age, mean (SD)`.**

```python
safety.table().add_summary("AGE", stats="mean (sd)").add_count("SEX")
```

If all rows of the table have the same statistic, its name stands once, below each treatment. The table at the top of
this page shows it.

**3. `ts.STATS` in `columns`: each statistic has a column.**

```python
(
    safety.table(columns=["TRT01A", ts.STATS])
    .add_summary("AGE", stats=["n", "mean (sd)", "median"])
)
```

## Change the names of the statistics

`.stat_labels()` changes these names, wherever they stand. Write the statistic first, then your text:

```python
(
    safety.table()
    .add_summary("AGE", stats=["n", "mean (sd)", "median"])
    .stat_labels({"mean (sd)": "Mean (standard deviation)"})
)
```

`visible=False` takes a name away where the reader does not need it. If the table has different statistics, only one
name goes: the one that most rows have. Here two rows have `n (%)` and one row has `mean (SD)`. So `Sex, n (%)` becomes
`Sex`, `Age, mean (SD)` stays, and the note below the table says "n (%) where no other statistic is named.":

```python
(
    safety.table()
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
    .stat_labels(visible=False)
)
```

| Where the name stands | With `visible=False` |
|---|---|
| 1. In a row of its own | It stays. Without it, nobody knows what the number is |
| 2. After the name of a variable | It goes. If the table has different statistics, only the one with the most rows goes |
| 2. Once below each treatment | It goes |
| Your own text, `stats="Average: {mean:.1f}"` | It stays |
| 3. Above a column of its own, with `ts.STATS` | It stays, for the same reason as in 1 |

`own_column=True` prints the names of case 2 in a column of their own, beside the row labels:

```python
(
    safety.table()
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX")
    .stat_labels(own_column=True)
)
```

## Next step

- [Choose the statistics](stats.md)
- [Change the look](style.md)
- [The layout of a figure](figures/layout.md): the same page for figures.
