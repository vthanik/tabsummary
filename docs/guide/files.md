# Save to PDF, Word and RTF

The companion package `tabular-report` lays out a table on pages. It adds the title, footnotes and page
numbers, and repeats the column headings on every page.

```python
import pandas as pd
import tabular_report as tr
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
table = safety.summary({"AGE": "Age (years)", "SEX": "Sex", "WEIGHTBL": "Weight (kg)"})

report = tr.Report(table).title("Table 1", "Baseline characteristics")
report
```

`tr.Report(table)` uses the rows, headings and footnotes of the table. The file extension determines the
format:

```{.python .skip}
report.save("table-1.pdf", "table-1.docx", "table-1.rtf")
```

## Add a footnote or change the page

Your footnotes follow those of the table. If the table explains abbreviations, that line stays the last one:

```python
(
    tr.Report(table)
    .title("Table 1", "Baseline characteristics")
    .footnote("Source: ADSL.", position="first")
    .footnote("Age is the age at the first dose.")
    .page(orientation="portrait", font_size=9)
)
```

The website of `tabular-report` describes all options: page numbers, headers, bold rows, colors, and a
journal layout with `.pipe(tr.journal)`.

## Center the values or line up the numbers

In Courier New, the usual font of study reports, the numbers of a column stand below each other. In
Times New Roman and Arial, each value is centered below its heading. To line up the numbers in these
fonts too, name the groups as they are in your data:

```{.python .skip}
tr.Report(table).pipe(tr.journal).style(columns=["Placebo", "Drug"], align="decimal")
```

## Tables that are too wide

If the values in a cell wrap to a second line, the page is too narrow. Use a smaller font or fewer
decimal places:

```{.python .skip}
tr.Report(table).page(font_size=8)
```

## Figures

Use `tr.figure` to lay out a figure on a page:

```python
patients = pd.read_csv("data/lung.csv")
curves = ts.survival(
    patients, time="days", event={"died": 1}, by="sex", time_unit="days"
).plot()
tr.figure(curves).title("Figure 1", "Survival of men and women")
```

## HTML

```{.python .skip}
report.save("table-1.html")
```

You can also copy a table from a notebook and paste it into Word.

## Show a table in a terminal

In `python` or `ipython`, enter the name of the table. It is shown as text:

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

In a script, use `print(table)`.

`print(tr.Report(table))` also shows the titles and footnotes. A figure cannot be shown as text: the
terminal shows its name and footnotes. Save it to a file to view it, for example with
`figure.save("survival.png")`.

## Long tables in a notebook

Jupyter, marimo and VS Code show a table of up to 100 rows in full. Longer tables are shown in pages of 50
rows, with navigation buttons and a `Show all` button. A saved file always contains all rows. Set another
page length, or turn paging off:

```{.python .skip}
tr.Report(table).view(rows=30)
tr.Report(table).view(rows="all")
```

## Style a table with `great_tables`

`.gt()` converts the table to a `great_tables` object, so all methods of that package are available:

```python
table.gt().tab_header("Baseline characteristics").tab_options(table_font_size="13px")
```
