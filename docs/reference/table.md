{{signature}}

There are two ways to start a table. Both take the same words:

- `ts.table(data, id=...)` if everything is in one data frame.
- `safety.table(...)` if a study has several data frames. `safety` is the result of
  [`ts.subject_data`](subject_data.md), which says once who is counted. The table then needs no `id`.

`table` says what stands where. The rows come from the steps behind it, such as
[`.add_count()`](table/add_count.md). Each step returns a table and leaves the one before it as it was.

## See also

| | |
|---|---|
| [`subject_data`](subject_data.md) | Say once who is counted, for all tables of a study |
| [`Table.add_count`](table/add_count.md), [`Table.add_summary`](table/add_summary.md) | Add rows |
| [`Table.add_comparison`](table/add_comparison.md) | Add differences, ratios and p-values |
| [Titles, borders and files](table/look.md) | Titles, footnotes, borders, page size, saving |
| [Cross tables and shift tables](../guide/shift.md) | User guide |

## Parameters

`data`
:   Data frame of pandas or Polars.

    - In `ts.table`: the data of the table, for example `ts.table(adsl, id="USUBJID")`.
    - In `safety.table`: the records that you count, such as adverse events or visits, for example
      `safety.table(adae)`. They are joined with the subjects through `id`, and need no column with the
      treatment. Subjects without a record still count in N. A subject who is only in the records raises an
      error, because the treatment is unknown.
    - Left out in `safety.table()`: the table is about the subject data themselves, for example the age.
    - Left out in `ts.table()`: a table of [finished numbers](table/add_numbers.md).

`id`
:   Who a row is. Needed in `ts.table` if you give data.

    - The column with the subject, for example `id="USUBJID"`. A subject may have several rows and counts
      once in each cell. N is the number of subjects in `data`. Adverse events hold only the subjects with an event,
      so start with [`ts.subject_data`](subject_data.md) for the percentage of all subjects.
    - `"row"` if each row is one person, for example `id="row"`.

    `safety.table` has no `id`: it is in `ts.subject_data`. To count events and not subjects, write `id` in
    [`.add_part()`](table/add_part.md).

`where`
:   Uses only these records, for example `where={"TRTEMFL": "Y"}`. N in the headings does not change: to count
    other subjects in N, write `where` in [`ts.subject_data`](subject_data.md). `safety.table` therefore stops if
    the column belongs to the subjects, such as the sex. For one row, write `where` in the step that adds it.

    - The column has one value, for example `{"AVISIT": "Week 8"}`.
    - It has one of several values, for example `{"PARAMCD": ["ALT", "BILI"]}`.
    - A comparison with `>`, `>=`, `<` or `<=`, for example `{"AVISITN": ">1"}`. A comma joins two of them:
      `{"AGE": ">=65, <75"}`.
    - There is a value, `{"ASTDY": "not missing"}`, or there is none, `{"ASTDY": None}`.
    - Any value except one, or an empty cell, for example `{"AESEV": "!=MILD"}`.

    With several columns, all conditions must be true.
    [All conditions](../guide/order.md#select-rows-with-where), also for dates.

`columns`
:   What stands beside each other.

    - One column, for example `columns="TRT01A"`: a column for each treatment.
    - A list, the outer one first, for example `columns=["TRT01A", "SEX"]`: women and men inside each
      treatment. The last ones may come from the records, for example `["TRT01A", "ANRIND"]`.
    - `"statistics"`: the statistics stand beside each other, for example
      `columns=["TRT01A", "statistics"]`.
    - `"variables"`: the numeric columns stand beside each other, for example value and change.
    - `False`: one column with all subjects.

    Default: the column `by` of `ts.subject_data`, or one column with all subjects if there is no `by` or if it
    stands in `sections` or `pages`.

`sections`
:   Columns with a heading for each value above its rows, for example `sections="PARAM"`, or
    `sections=["PARAM", "AVISIT"]` for the visits inside each test. Default: no sections.

    A subject counts once in each section. A column of the subjects also works, for example `sections="SEX"`. N
    is then written beside each heading, because it differs from section to section.

`subgroups`
:   Columns of the subjects, for example `subgroups=["SEX", "AGEGR1"]`. The rows stand first for all subjects
    and then again for each value, with its own N. Default: no subgroups.

    A column of the records, such as the visit, belongs in `sections`.

`pages`
:   Columns with a page for each value, for example `pages="PARAM"`. Two columns give a page for each
    combination. Default: one page.

    If the column belongs to the subjects, for example `pages="SEX"`, N in the headings is that of the page.

`total`
:   Adds a column with all subjects of the treatments in the table.

    - `True`: the heading is "Total".
    - A text: your own heading, for example `total="All subjects"`.

    For a column with some of the treatments, use `levels`, for example
    `{"TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]}}`.

`percent_of`
:   What 100 % is. The step `add_count` can write it again for its own rows.

    - `"N"`: all subjects of the column, as in its heading. Someone without a value stays in the 100 %.
    - `"non-missing"`: the subjects with a value, so that the rows of a column of the data add up to 100 %.
    - `"with a record"`: the subjects with a record in this column and section, for example with a value at this
      visit.
    - `"row"`: the total of the row over all columns. If a second column stands beside the treatment, as in a shift
      table, it is the total within each treatment: of those who were normal at baseline, how many are high later?
    - A column, for example `percent_of="ANRIND"`: the subjects with the same value of it. For a column of the
      subjects, such as the sex, these are all of them, also those without a record.

    If it is not `"N"`, a note below the table names it.

`per_subject`
:   Chooses one value for each subject who has several, for example the worst grade.

    - `{"ATOXGR": "highest"}` or `"lowest"` for a number.
    - A list for a text, the lowest value first, for example
      `{"AESEV": ["MILD", "MODERATE", "SEVERE"]}`. The last one that a subject has is used.
    - `{"AESEV": "each"}`: a subject counts in each of its values, so the rows can add up to more than N.

    The choice is made anew in each place of the table: with `add_count("AESEV", inside="AEDECOD")`, once for each
    term. Without `per_subject`, a table stops with an error if a subject has several numeric grades, stands in
    several columns, or has several values for a mean. A text such as the severity then counts in each of its
    rows, and a note says so.

`levels`
:   Order, names and classes of the values of a column.

    - A list sets the order, for example `{"AVISIT": ["Baseline", "Week 8", "Week 24"]}`.
    - The name of another column sorts by it, for example `{"AVISIT": "AVISITN"}`.
    - A dictionary also renames, the printed text first, for example `{"SEX": {"Women": "F", "Men": "M"}}`.
    - A list on the right combines values, for example `{"ATOXGR": {"Grade 3-4": [3, 4]}}`.
    - A comparison makes classes of a number, for example
      `{"AGE": {"Below 65": "<65", "65 or more": ">=65"}}`. All conditions of `where` work here.
    - `None` stands for a missing value, for example `{"SEX": ["F", "M", None]}`. By default, missing values have a
      row "Missing" at the end.

    A value that you list is always shown, with 0 if nobody has it. One that you do not list is excluded, and a
    note counts it. By default, the order [comes from the data](../guide/order.md#set-the-order-of-the-values).

`labels`
:   Texts for your columns, for example `{"AGE": "Age (years)"}`. Names that the table does not use are ignored,
    so one dictionary works for all tables. Default: the labels of the data frame, or the names of the columns.
    [Labels of a SAS file](../guide/subjects.md#use-the-labels-of-a-sas-file).

## Examples

The data come from a public CDISC study: `adsl` has one row for each subject, `adae` one for each adverse
event, and `adlb` one for each laboratory test and visit.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adlb = pd.read_csv("data/adlb.csv")
```

### One data frame

Say who a row is with `id`, and what stands beside each other with `columns`:

```python
ts.table(adsl, id="USUBJID", columns="TRT01A").add_summary("AGE").add_count("SEX")
```

If each row is one person and no column says who, write `id="row"`:

```python
penguins = pd.read_csv("data/penguins.csv")
ts.table(penguins, id="row", columns="species").add_summary("body_mass")
```

### Several data frames

Give the subjects once. Every table then knows N and the treatment, also for the adverse events:

```python
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
safety.table(adae).add_count(label="Any adverse event").add_count("AESEV", stats="events")
```

### `columns=`: beside each other

The outer column comes first:

```python
safety.table(columns=["TRT01A", "SEX"]).add_summary("AGE", stats=["n", "mean (sd)"])
```

`"statistics"` puts the statistics beside each other. The treatments are then rows, here through `sections`:

```python
(
    safety.table(columns="statistics", sections="TRT01A").add_summary(
        "AGE", "WEIGHTBL", stats=["n", "mean", "sd", "median", "min, max"]
    )
)
```

`"variables"` puts the numeric columns beside each other, for example the value and its change:

```python
(
    safety.table(
        adlb,
        columns=["TRT01A", "variables"],
        sections="AVISIT",
        where={"PARAMCD": "ALT"},
        levels={"AVISIT": "AVISITN"},
        labels={"AVAL": "Value", "CHG": "Change"},
    ).add_summary("AVAL", "CHG", stats="mean (sd)")
)
```

`False` leaves the treatment out:

```python
safety.table(columns=False).add_count("RACE")
```

### `sections=`: a heading for each value

Two columns: the visits stand inside each laboratory test.

```python
(
    safety.table(
        adlb,
        sections=["PARAM", "AVISIT"],
        where={"PARAMCD": ["ALT", "BILI"]},
        levels={"AVISIT": "AVISITN"},
    ).add_summary("AVAL", stats=["n", "mean (sd)"])
)
```

### `subgroups=`: all subjects, then each subgroup

```python
(
    safety.table(
        subgroups="SEX",
        levels={"SEX": {"Women": "F", "Men": "M"}},
        labels={"SEX": "Sex"},
    ).add_summary("AGE", stats="mean (sd)")
)
```

### `pages=`: a page for each value

```{.python .pages}
(
    safety.table(
        adlb,
        pages="PARAM",
        sections="AVISIT",
        where={"PARAMCD": ["ALT", "BILI"]},
        levels={"AVISIT": "AVISITN"},
    )
    .add_summary("CHG", stats=["n", "mean (sd)"])
    .title("Change from baseline", "{PARAM}")
)
```

`{PARAM}` in a title is the value of the page.

### `total=`: a column with all subjects

```python
safety.table(total="All subjects").add_count("SEX")
```

### `percent_of=`: what 100 % is

The liver value at the last visit. By default, 100 % is N, so subjects without this visit count too:

```python
last = {"PARAMCD": "ALT", "AVISIT": "Week 24"}
order = {"ANRIND": ["LOW", "NORMAL", "HIGH"]}
safety.table(adlb, where=last, levels=order).add_count("ANRIND")
```

With `"with a record"`, only subjects with a value at this visit count:

```python
(
    safety.table(adlb, where=last, levels=order, percent_of="with a record")
    .add_count("ANRIND", stats="n/N (%)")
)
```

### `per_subject=`: one value for each subject

A subject with several adverse events counts once, with the most severe one:

```python
(
    safety.table(adae, per_subject={"AESEV": ["MILD", "MODERATE", "SEVERE"]})
    .add_count("AESEV")
)
```

With `"each"`, a subject with a mild and a severe event counts in both rows, so the percentages add up to more
than 100 %:

```python
safety.table(adae, per_subject={"AESEV": "each"}).add_count("AESEV")
```

### A shift table

The rows are the category at baseline and the columns the highest one after it. `percent_of="row"` answers the
question: of those who were normal, how many became high?

```python
names = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
(
    safety.table(
        adlb,
        columns=["TRT01A", "ANRIND"],
        where={"PARAMCD": "ALT", "AVISITN": ">1"},
        percent_of="row",
        per_subject={"ANRIND": ["LOW", "NORMAL", "HIGH"]},
        levels={"ANRIND": names, "BNRIND": {"Normal": "NORMAL", "High": "HIGH"}},
        labels={"BNRIND": "Baseline", "ANRIND": "Highest value after baseline"},
    ).add_count("BNRIND")
)
```

### `levels=`: order, names and classes

```python
(
    ts.table(
        adsl,
        id="USUBJID",
        columns="TRT01A",
        levels={
            "TRT01A": {"Placebo": "Placebo", "Any dose": ["Low Dose", "High Dose"]},
            "AGE": {"Below 65": "<65", "65 to 80": ">=65, <=80", "Above 80": ">80"},
        },
        labels={"AGE": "Age (years)"},
    ).add_count("AGE")
)
```

### Errors

`data` without `id`:

```{.python .error}
ts.table(adsl, columns="TRT01A")
```

A column that does not exist:

```{.python .error}
safety.table(sections="GENDER")
```

Subjects with several values, and nobody says which one counts:

```{.python .error}
print(safety.table(adlb, where={"PARAMCD": "ALT"}).add_summary("AVAL"))
```
