# Your first table in five minutes

A summary table says, for each group in your data, how many people there are, what their
average is, and how many are in each category. You have the data in a data frame. This page
makes the table.

## The words on this page

| Word | What it means |
|---|---|
| Data frame | A table in Python, from pandas or Polars |
| Group | People who belong together, for example everybody who got the same treatment |
| Mean (SD) | The average, and how far the values spread around it |
| Median | The value in the middle: half of the people are below it |
| p-value | How often chance alone would give a difference at least this large |

## 1. Install the package

It is not on PyPI yet, so you install it from GitHub. You need Python 3.11 or newer. Type:

```bash
pip install git+https://github.com/vthanik/tabular-summary pandas
```

## 2. Have one row for each person

Copy this into a file or a notebook cell. It types in twelve people, so you need no file.

```python
import pandas as pd
import tabular_summary as ts

people = pd.DataFrame({
    "group":  ["Exercise"] * 6 + ["No exercise"] * 6,
    "age":    [61, 54, 47, 66, 58, 52, 63, 49, 55, 60, 57, 68],
    "weight": [71.2, 80.5, 64.0, 77.3, 69.8, 90.1, 82.4, 75.0, 88.6, 93.2, 70.7, None],
    "smokes": ["no", "no", "yes", "no", "no", "yes"] + ["yes", "no", "yes"] * 2,
})
people.head(3)
```

One weight is missing. That is on purpose.

## 3. Ask for the table

Name the columns to describe. `by=` names the column with the groups.

```python
ts.summary(people, ["age", "weight", "smokes"], by="group")
```

You wrote no statistics, so the package chose them. A column of numbers gets four rows. A
column of words gets a count and a percent. `n` is 5 for one weight: nobody hid the missing one.

## 4. Write your own names

Use a dictionary: first the column, then the text for the reader.

```python
ts.summary(
    people,
    {"age": "Age (years)", "weight": "Weight (kg)", "smokes": "Smokes"},
    by="group",
)
```

## 5. Say what stands in a cell

Write the cell as you want to see it. One text makes one row.

```python
table = ts.summary(
    people,
    {"age": "Age (years)", "weight": "Weight (kg)", "smokes": "Smokes"},
    by="group",
).stats("mean (sd)")
table
```

You can also write `"median (q1, q3)"`, `"n/N (%)"` and [much more](guide/stats.md).

## 6. Say how exact the numbers are

```python
table = table.precision(sd="data+1", percent=".0%")
table
```

`"data+1"` means one decimal more than your data have. `".0%"` means no decimals, with the
percent sign.

## 7. Compare the groups

```python
table.p_values()
```

Read the notes below the table. They name the test. With twelve people these p-values say
little; they only show how the step works.

## 8. Save it

`tabular-report` was installed with the package. It writes the files.

```{.python .skip}
import tabular_report as tr

report = tr.Report(table.p_values()).title("Table 1", "People at the start")
report.save("table-1.docx", "table-1.pdf")
```

## The same with your own data

Change three things in this block, the words in `<angle brackets>`:

```{.python .skip}
import pandas as pd
import tabular_summary as ts

data = pd.read_csv("<your file>.csv")
ts.summary(data, ["<a column>", "<another column>"], by="<the column with the groups>")
```

If you leave the list out, you get every column. If something does not fit, the package
stops and says what to write. [The messages, and what to do](guide/questions.md).

## Where to go next

| You have | Read |
|---|---|
| No plan yet | [Which table do I need?](guide/which-table.md) |
| An article with one table of patients | [What stands in a cell](guide/stats.md), then [p-values](guide/compare.md) |
| A clinical trial with several data sets | [Say once who the subjects are](guide/subjects.md) |
| Adverse events, medicines or injuries: many rows for one person | [Adverse events and other events](guide/events.md) |
| Values at several visits | [Values over time](guide/over-time.md) |
| Time until something happened | [Time to event](guide/survival.md) |

The other pages read small files from a folder `data`. [Take them here](data.md), so that
you can run every example.
