# Save to PDF, Word and RTF

The companion package `tabreport` lays out a table on pages. It adds the title, footnotes and page
numbers, and repeats the column headings on every page.

```python
import pandas as pd
import tabreport as tr
import tabsummary as ts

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

### Excel

`report.save("table-1.xlsx")` writes the whole table on one sheet. A single number such as `75.0` is a number that
Excel can add and sort; `12 (34.5)` and `<0.001` are text, exactly as printed. It needs one more package:
`pip install xlsxwriter`. `tr.save([table_1, table_2], "all.xlsx")` makes one sheet for each table.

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

The website of `tabreport` describes all options: page numbers, headers, bold rows, colors, and a
journal layout with `.pipe(tr.journal)`.

## One page for each value, in one document

This is known as "page by". Make one table for each value in a loop, and give the list of tables to
`tr.save`. It writes one document. Each table starts on a new page, and the page numbers continue.

One page for each laboratory test:

```{.python .skip}
adlb = pd.read_csv("data/adlb.csv")

reports = []
for test in adlb["PARAM"].unique():
    table = safety.over_time(adlb, "AVAL", time="AVISIT", where={"PARAM": test})
    reports.append(tr.Report(table).title("Laboratory values by visit", test))

tr.save(reports, "laboratory.pdf", "laboratory.docx", "laboratory.rtf")
```

One page for each subgroup of the subjects, for example women and men. `split_by` divides the subjects, so N
in the headings is that of the subgroup:

```{.python .skip}
reports = []
for sex, subjects in safety.split_by("SEX").items():
    table = subjects.summary({"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"})
    reports.append(tr.Report(table).title("Baseline characteristics", f"Sex: {sex}"))

tr.save(reports, "baseline.pdf", "baseline.docx", "baseline.rtf")
```

The complete examples: [one page for each laboratory test](../examples/one-page-each.md), [one page for
each line of therapy](../examples/response-dose.md) and [one page for each stage of a
cancer](../examples/survival-stage.md).

## Center the values or line up the numbers

A table has the system font of your computer on a screen, with 10 points, and Courier New in PDF, Word and
RTF, with 9 points. In both, the numbers of a column stand below each other. In Times New Roman and Arial,
each value is centered below its heading. To line up the numbers in these
fonts too, name the groups as they are in your data:

```{.python .skip}
tr.Report(table).pipe(tr.journal).style(columns=["Placebo", "Drug"], align="decimal")
```

## Tables that are too long

A long table continues on the next page. The title, the column headings and the footnotes are printed on every
page, and a class stays together with its terms if it fits on one page. You do not have to set anything:

```{.python .pages}
adae = pd.read_csv("data/adae.csv")
events = safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    at_least="5%",
)
long = tr.Report(events).title("Table 2", "Adverse events by class and term")
long.page(rows_per_page=14)
```

`rows_per_page` sets the largest number of rows on a page. Without it, a page has as many rows as fit.

### Repeat the heading of a class

A page can also end inside a class. `keep_rows` allows it: here at least 3 rows of the class stay before the
break, and at least 2 follow. The next page then repeats the name of the class with `(continued)`:

```{.python .pages}
long.page(rows_per_page=11, keep_rows={"before": 3, "after": 2})
```

| You want | Write in `.page()` |
|---|---|
| The heading again, with `(continued)` | nothing |
| Your own word | `repeat_groups="(cont.)"` |
| No heading at the top of the next page | `repeat_groups=False` |
| A word on every page after the first | `continuation="(continued)"` |

In Word and RTF files, Word decides where a page ends. There, `(continued)` needs `rows_per_page`.

## Tables that are too wide

If the values in a cell wrap to a second line, the page is too narrow. Use a smaller font,
`tr.Report(table).page(font_size=8)`, or fewer decimal places.

If that is not enough, divide the columns between several pages. `panels` lists the columns of each page, by the
names of the groups. The row labels are repeated on every page:

```{.python .pages}
long.page(
    panels=[["Placebo", "Low Dose"], ["High Dose"]],
    rows_per_page=14,
    continuation="(continued)",
)
```

`panels=3` divides the columns into 3 equal parts. [A complete example](../examples/wide-table.md) has three
columns for each treatment. If the class and the term stand in two columns, name both in `repeat_columns`:

```{.python .pages}
beside = events.headings("column", names=["System organ class", "Preferred term"])
tr.Report(beside).title("Table 2", "Adverse events by class and term").page(
    panels=[["Placebo", "Low Dose"], ["High Dose"]],
    repeat_columns=["label_1", "label_2"],
    rows_per_page=8,
)
```

`label_1` and `label_2` are the names of the columns with the row labels, from left to right. The website of
`tabreport` shows [all settings of a page](https://vthanik.github.io/tabreport/guide/pages.html).

## Figures

Use `tr.figure` to lay out a figure on a page:

```python
patients = pd.read_csv("data/lung.csv")
curves = ts.survival(
    patients, time="days", event={"died": 1}, by="sex", time_unit="days"
).plot()
tr.figure(curves).title("Figure 1", "Survival of men and women")
```

## Insert final tables into your own Word document

When the tables are reviewed and final, `.to_docx()` of the report puts them into an article or report
that you wrote in Word. Write a mark such as `[Table 1]` on a line of its own there. The table or figure
takes its place:

```{.python .skip}
import docx  # pip install python-docx

document = docx.Document("article.docx")
tr.Report(table).title("Table 1", "Baseline characteristics").to_docx(document, at="[Table 1]")
tr.figure(figure).title("Figure 1").to_docx(document, at="[Figure 1]")
document.save("article-with-tables.docx")
```

To store an approved report and insert it later, from any program, use `pickle`. [How to do
it](https://vthanik.github.io/tabreport/guide/files.html#keep-a-finished-report-for-later) is in the
documentation of `tabreport`.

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
    >>> import tabsummary as ts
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

    In [2]: import tabsummary as ts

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
