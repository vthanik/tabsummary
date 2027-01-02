# Your first table in ten words

Most tables need only ten words of this package. This page teaches them with a small made-up trial: ten patients
and six side effects, so you can check every number by counting.

## Terms on this page

| Term | Meaning | In the example below |
|---|---|---|
| Data frame | A table of data in Python, from pandas or Polars | The first table below |
| Variable | A column of your data | `pulse` |
| Subject | One person who is counted | Patient 1 |
| Record | One row of your data. A subject can have several | Patient 1 has two, one for each visit |
| Column | A column of the printed table | `Placebo` |
| Row | A row of the printed table | `Mean` in `Week 1`, with 75.0 and 66.0 |
| Statistic | A number that describes several values | `n` is how many values there are, `Mean` is their average |
| Row group | Rows of the printed table below a label of their own | `Week 1` |
| Page | A part of the printed table with its own title and column headers. A short table has one | The whole second table |
| N | The number of subjects in a column. It stands below the label and is the 100% | 2 |

These are the data, with one row for each patient and visit:

```{.python .quiet}
import pandas as pd
import tabsummary as ts

visits = pd.DataFrame({
    "patient": [1, 1, 2, 3, 4, 4],
    "treatment": ["Placebo", "Placebo", "Placebo", "Drug", "Drug", "Drug"],
    "visit": ["Week 1", "Week 2", "Week 1", "Week 1", "Week 1", "Week 2"],
    "pulse": [70, 72, 80, 64, 68, 66],
})
visits
```

And this is the table made from them:

```{.python .quiet}
(
    ts.table(
        visits,
        id="patient",
        columns="treatment",
        row_groups="visit",
        levels={"treatment": ["Placebo", "Drug"]},
    )
    .add_summary("pulse", stats=["n", "mean"], label=False)
    .row_labels(header="Pulse")
    .title("Pulse at each visit")
)
```

`Placebo` is a value of the variable `treatment` in the data, and a column in the table. Patients 1 and 2 had a pulse of
70 and 80 in week 1, so the mean is 75.0. [All parts of a table](guide/parts.md)

## 1. Install the package

Type this in a terminal. [Installation](install.md) explains each step, also for Windows, uv and Jupyter:

```bash
pip install git+https://github.com/vthanik/tabsummary pandas
```

## 2. Prepare two data frames

Copy this block into a script or a notebook cell. `patients` has one row for each patient, and `effects` one row
for each side effect:

```python
import pandas as pd
import tabsummary as ts

patients = pd.DataFrame({
    "patient":   [1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
    "treatment": ["Placebo", "Drug"] * 5,
    "treated":   ["yes"] * 9 + ["no"],
    "age":       [61, 54, 47, 66, 58, 52, 63, 49, 55, 60],
    "sex":       ["F", "M", "F", "F", "M", "F", "M", "F", "F", "M"],
})
effects = pd.DataFrame({
    "patient": [1, 2, 2, 4, 6, 6],
    "effect":  ["Headache", "Headache", "Headache", "Rash", "Headache", "Rash"],
    "serious": ["no", "no", "no", "yes", "no", "no"],
})
patients
```

Patient 10 never took a treatment. Patient 2 had two headaches.

## 3. Say who is counted: `subject_data` and `where`

```python
treated = ts.subject_data(
    patients, id="patient", by="treatment", where={"treated": "yes"}
)
treated
```

- `id` names the variable with the subject.
- `by` names the variable with the groups to compare. Each group gets a column.
- `where` chooses the subjects. Write the variable, then its value. Patient 10 is not counted, so N is 4 and 5.

Write this once. Every table that you make from `treated` counts the same patients.

## 4. Make a table: `table`, `add_summary` and `add_count`

Start with `.table()`, then add the rows. `add_summary` describes a variable with numbers.
`add_count` counts the subjects with each value of a variable:

```python
treated.table().add_summary("age").add_count("sex")
```

In a script, write `print(...)` around the line to see the table.

## 5. Choose the numbers: `stats`

Write a cell as it should look. A list gives one row for each text:

```python
treated.table().add_summary("age", stats=["n", "mean (sd)"]).add_count("sex")
```

Mean (SD) is the average with the standard deviation, which measures the spread around it. Other texts are
`"median (q1, q3)"` and `"min, max"`. [All statistics](guide/stats.md)

## 6. Set the order and the names: `levels`

The columns stood in alphabetical order, and the sexes had the codes of the data. A list in `levels` sets the order
of the values. A dictionary also gives them names: first the name to print, then the value in the data.

```python
treated = ts.subject_data(
    patients,
    id="patient",
    by="treatment",
    where={"treated": "yes"},
    levels={
        "treatment": ["Placebo", "Drug"],
        "sex": {"Women": "F", "Men": "M"},
    },
)
treated.table().add_summary("age", stats=["n", "mean (sd)"]).add_count("sex")
```

A long line is easier to read with brackets around it and one step on each line, as in the next example.

## 7. Add a title and a note, and save it: `title`, `add_footnote` and `save`

```python
(
    treated.table()
    .add_summary("age", stats=["n", "mean (sd)"])
    .add_count("sex")
    .title("Table 1", "Patients at baseline")
    .add_footnote("All patients who took the treatment.")
    .save("table-1.docx", "table-1.pdf", "table-1.rtf", "table-1.xlsx")
)
```

The end of each name chooses the kind of file: Word, PDF, RTF or Excel. [More about files](guide/files.md)

## 8. Count side effects

Give the second data frame to `.table()`. `rows` adds a row that counts everybody with a record, and is the
text of this row:

```python
(
    treated.table(effects)
    .add_count(rows="Any side effect")
    .add_count("effect")
    .add_count(rows="Serious side effect", where={"serious": "yes"})
)
```

Check it by hand:

- Patients 2 and 6 had a headache, so Drug has 2 of 4. Patient 2 had two headaches and counts once.
- Patient 8 had no side effect and has no row in `effects`, but still counts in N.
- `effects` does not say who got which treatment. The package finds it through `id`.

The label "effect" at the left is the name of the variable. The step `.row_labels(header="Side effect")` prints
another text there.

## Three rules

1. **`table()` says what stands where. `add_` adds a row, a column or a note.** All other steps change the look. If
   you write such a step twice, the second one changes only what it names.
2. **Where you write `where` decides what it does.** In `subject_data()` it chooses the subjects and changes N. In
   `table()` it only filters the records. In a step such as `add_count()` it chooses who is counted in this row.
3. **N counts the subjects in each column.** A split by sex changes N, because each person has one sex. A split by
   visit or by grade does not change it.

Rule 2 in one table: women with a side effect, out of all patients.

```python
(
    treated.table(effects)
    .add_count(rows="Any side effect")
    .add_count(rows="Any side effect, women", where={"sex": "F"})
)
```

To make N count only women, write `where={"treated": "yes", "sex": "F"}` in `subject_data()`.

## The ten words

| Word | What it does |
|---|---|
| `subject_data` | Says who is counted, with `id` and `by` |
| `table` | Starts a table |
| `where` | Chooses subjects or records |
| `levels` | Sets the order and the names of values |
| `add_summary` | Adds rows with means, medians and other statistics |
| `add_count` | Adds rows with numbers of subjects. `rows` adds one row for everybody with a record |
| `stats` | Chooses the numbers in the cells |
| `title` | Sets the lines above the table |
| `add_footnote` | Adds a note below the table |
| `save` | Writes the files |

## If something goes wrong

The message says what is wrong and what to write. Here the side effects are missing:

```{.python .error}
treated.table().add_count("effect")
```

[Common questions and errors](guide/questions.md)

## Use your own data

Copy this block and replace the parts in `<angle brackets>`. If your data have no variable that identifies the person
and each row is one person, write `one_row_per_subject=True`:

```{.python .skip}
import pandas as pd
import tabsummary as ts

data = pd.read_csv("<your file>.csv")
people = ts.subject_data(
    data, id="<the variable with the person>", by="<the variable with the groups>"
)
(
    people.table()
    .add_summary("<a variable with numbers>")
    .add_count("<a variable with texts>")
    .title("<your title>")
    .save("<your table>.docx")
)
```

## Where to go next

| You have | Read |
|---|---|
| New data that you do not know yet | [Get to know your data](guide/first-look.md) |
| No specific table in mind | [Which table do I need?](guide/which-table.md) |
| An article with a baseline table | [Table 1 in Python](guide/table-1.md) |
| Groups that you want to compare | [Compare groups](guide/compare.md) |
| A clinical trial with several populations | [Subject data and N](guide/subjects.md) |
| A scale, a loop or a condition to write in Python | [Do this in Python](guide/python.md) |
| Data in the ADaM or SDTM standard | [ADaM and SDTM data](guide/cdisc.md) |
| Adverse events, medications or injuries | [Adverse events and other events](guide/events.md) |
| Measurements at several visits | [Values over time](guide/over-time.md) |
| The time until an event | [Time to event](guide/survival.md) |
| An AI assistant that writes your programs | [Use with an AI assistant](skill.md) |
