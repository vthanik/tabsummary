# Your first table in five minutes

A summary table describes the groups in a study: how many participants there are, the average of each
measurement, and the number in each category. This page builds one from a data frame, step by step.

## Terms on this page

| Term | Meaning |
|---|---|
| Data frame | A table in Python, from pandas or Polars |
| Group | Participants who are analyzed together, for example all who received the same treatment |
| Mean (SD) | The average and the standard deviation, which measures the spread around it |
| Median | The middle value: half of the values lie below it |
| p-value | The probability of a difference at least this large if the groups did not really differ |

## 1. Install the package

The package is not on PyPI yet, so install it from GitHub. Python 3.11 or later is required. Type
this in a terminal:

```bash
pip install git+https://github.com/vthanik/tabsummary pandas
```

### Check that it works

Copy this program and run it. It reads two files from this website, so you do not have to download
anything. In a script, write `print(table)` in the last line.

```python
import pandas as pd
import tabsummary as ts

data = "https://vthanik.github.io/tabsummary/examples/data/"
adsl = pd.read_csv(data + "adsl.csv")
adae = pd.read_csv(data + "adae.csv")

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
table = safety.counts(adae, {"AEDECOD": "Adverse event"}, at_least="15%")
table
```

`adsl` has one row for each patient of a clinical trial, and `adae` one row for each adverse event. The other
pages read such files from a folder: `pd.read_csv("data/adsl.csv")`. To run them, write the address of the
website in place of `data/`, or [download the folder](data.md).

## 2. Prepare data with one row per person

Copy this block into a script or a notebook cell. It creates a small data set with twelve people:

```python
import pandas as pd
import tabsummary as ts

people = pd.DataFrame({
    "group":  ["Exercise"] * 6 + ["No exercise"] * 6,
    "age":    [61, 54, 47, 66, 58, 52, 63, 49, 55, 60, 57, 68],
    "weight": [71.2, 80.5, 64.0, 77.3, 69.8, 90.1, 82.4, 75.0, 88.6, 93.2, 70.7, None],
    "smokes": ["no", "no", "yes", "no", "no", "yes"] + ["yes", "no", "yes"] * 2,
})
people.head(3)
```

One weight is missing on purpose.

## 3. Create the table

List the columns to describe. `by` names the column that defines the groups:

```python
ts.summary(people, ["age", "weight", "smokes"], by="group")
```

You did not choose any statistics, so the table shows the defaults. A numeric column gets four rows,
and a text column gets a count and a percentage for each category. For weight, `n` is 5 in one group
because of the missing value.

## 4. Add labels

Use a dictionary: the column name, then the label to print.

```python
ts.summary(
    people,
    {"age": "Age (years)", "weight": "Weight (kg)", "smokes": "Smokes"},
    by="group",
)
```

## 5. Choose the statistics

Write the cell as it should appear. Each string makes one row:

```python
table = ts.summary(
    people,
    {"age": "Age (years)", "weight": "Weight (kg)", "smokes": "Smokes"},
    by="group",
).stats("mean (sd)")
table
```

The table shows only the statistics that you choose. One weight is missing, so a note counts it. If you
want this number in a row of the table, add `missing=True` to `ts.summary()`. If you want the number of
values, add `"n"`: `.stats(["n", "mean (sd)"])`.

Other examples are `"median (q1, q3)"` and `"n/N (%)"`. [See all statistics](guide/stats.md).

## 6. Set the decimal places

```python
table = table.precision(sd="data+1", percent=".0%")
table
```

`"data+1"` is one decimal place more than the data have. `".0%"` is no decimal places and a percent
sign.

## 7. Compare the groups

```python
table.p_values()
```

The footnotes name the test for each row. With only twelve people these p-values have little
meaning. They only show how the step works.

## 8. Save the table

The package `tabreport` was installed together with this one. It writes the files:

```{.python .skip}
import tabreport as tr

report = tr.Report(table.p_values()).title("Table 1", "People at the start")
report.save("table-1.docx", "table-1.pdf")
```

## Use your own data

Copy this block and replace the parts in `<angle brackets>`:

```{.python .skip}
import pandas as pd
import tabsummary as ts

data = pd.read_csv("<your file>.csv")
ts.summary(data, ["<a column>", "<another column>"], by="<the column with the groups>")
```

Without the list, the table describes every column. If an input does not fit, the call raises an
error that explains how to correct it. [Common errors and what to do](guide/questions.md).

## Where to go next

| You have | Read |
|---|---|
| New data that you do not know yet | [Look at new data](guide/first-look.md) |
| No specific table in mind | [Which table do I need?](guide/which-table.md) |
| An article with a baseline table | [Choose the statistics](guide/stats.md), then [Compare groups](guide/compare.md) |
| A clinical trial with several data sets | [Define the study population](guide/subjects.md) |
| Data in the ADaM or SDTM standard | [ADaM and SDTM data](guide/cdisc.md) |
| Adverse events, medications or injuries, with several rows per person | [Adverse events and other events](guide/events.md) |
| Measurements at several visits | [Values over time](guide/over-time.md) |
| The time until an event | [Time to event](guide/survival.md) |
| An AI assistant that writes your programs | [Use with an AI assistant](skill.md) |
