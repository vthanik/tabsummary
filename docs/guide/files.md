# PDF, Word and RTF

The sister package `tabular-report` puts a table on pages. It adds the title, the notes, the page
numbers, and it repeats the headings on each page.

```python
import pandas as pd
import tabular_report as tr
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
table = safety.summary({"AGE": "Age (years)", "SEX": "Sex", "WEIGHTBL": "Weight (kg)"})

report = tr.Report(table).title("Table 1", "Patients at the start")
report
```

`tr.Report(table)` takes over the rows, the headings and the notes. The end of the file name says
which kind of file you get:

```{.python .skip}
report.save("table-1.pdf", "table-1.docx", "table-1.rtf")
```

## Add a note or change the page

The notes of the table stay. Yours come below them:

```python
(
    tr.Report(table)
    .title("Table 1", "Patients at the start")
    .footnote("SD, standard deviation.")
    .page(orientation="portrait", font_size=9)
)
```

Everything that a report can do is explained on the website of `tabular-report`: page numbers,
headers, bold rows, colours, and the look of a journal with `.pipe(tr.journal)`.

## A table that is too wide

If the numbers of a cell stand in two lines, the page is too narrow. Take smaller letters, or fewer
decimals:

```{.python .skip}
tr.Report(table).page(font_size=8)
```

## Figures

A figure goes on a page in the same way:

```python
patients = pd.read_csv("data/lung.csv")
curves = ts.survival(
    patients, time="days", event={"died": 1}, by="sex", time_unit="days"
).plot()
tr.figure(curves).title("Figure 1", "Survival of men and women")
```

## A web page

```{.python .skip}
report.save("table-1.html")
```

A table in a notebook can also be copied and pasted into Word.

## In a terminal

Start `python` or `ipython` and write the name of the table. You see it as text:

=== "python"

    ```{.text .no-copy}
    >>> import pandas as pd
    >>> import tabular_summary as ts
    >>> patients = pd.read_csv("data/lung.csv")
    >>> table = ts.summary(patients, ["age", "weight_loss"], by="sex")
    >>> table
    ─────────────────────────────────────────
                      Men           Women
                    N = 138         N = 90
    ─────────────────────────────────────────
    age
      n          138             90
      Mean (SD)   63.3 (9.14)    61.1 (8.85)
      Median      64.0           61.0
      Min, Max    39, 82         41, 77
    weight_loss
      n          128             86
      Mean (SD)   11.2 (12.98)    7.8 (13.18)
      Median       8.0            4.0
      Min, Max   -13, 68        -24, 52
    ─────────────────────────────────────────
    ```

=== "ipython"

    ```{.text .no-copy}
    In [1]: import pandas as pd

    In [2]: import tabular_summary as ts

    In [3]: patients = pd.read_csv("data/lung.csv")

    In [4]: table = ts.summary(patients, ["age", "weight_loss"], by="sex")

    In [5]: table
    Out[5]:
    ─────────────────────────────────────────
                      Men           Women
                    N = 138         N = 90
    ─────────────────────────────────────────
    age
      n          138             90
      Mean (SD)   63.3 (9.14)    61.1 (8.85)
      Median      64.0           61.0
      Min, Max    39, 82         41, 77
    weight_loss
      n          128             86
      Mean (SD)   11.2 (12.98)    7.8 (13.18)
      Median       8.0            4.0
      Min, Max   -13, 68        -24, 52
    ─────────────────────────────────────────
    ```

A script shows nothing by itself. Write `print(table)` there.

`print(tr.Report(table))` adds your titles and footnotes. A figure cannot be shown as text: you see
its name and its notes. Save it to look at it, for example with `figure.save("survival.png")`.

## A long table in a notebook

Jupyter, marimo and VS Code show a table of up to 100 rows whole. A longer one comes 50 rows at a
time, with buttons for the pages and one that says "Show all". A saved file always holds every row.
You can choose another number, or no pages:

```{.python .skip}
tr.Report(table).view(rows=30)
tr.Report(table).view(rows="all")
```

## Style it with `great_tables`

If you know the package `great_tables`, take the table from there. All of its functions work:

```python
table.gt().tab_header("Patients at the start").tab_options(table_font_size="13px")
```
