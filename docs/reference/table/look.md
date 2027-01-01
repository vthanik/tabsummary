# Titles, borders and files

These steps set the look of a table, the paper and the file. They stand in the same chain as the steps that calculate,
in any order. The package `tabreport` provides them, and its tables have the same steps. Each section here has one
example and a link to the page with all details.

| Step | What it does |
|---|---|
| [`title`](#title), [`add_footnote`](#add_footnote) | Text above and below the table |
| [`column_headings`](#column_headings), [`row_labels`](#row_labels), [`section_headings`](#section_headings) | Headings and labels |
| [`cells`](#cells), [`borders`](#borders), [`blank_lines`](#blank_lines), [`texts`](#texts), [`no_data`](#no_data) | Single cells, lines, empty rows, other texts |
| [`theme`](#theme) | Look of the whole table |
| [`page`](#page), [`page_header`](#page_header), [`page_footer`](#page_footer), [`page_breaks`](#page_breaks) | The paper |
| [`save`](#save) | Write the file |

Many steps take the same words for the look of a text: `bold`, `italic`, `underline`, `color`, `background`, `fontsize`
and `align`. A color is a name such as `"navy"` or a code such as `"#1F4E79"`. `visible=False` hides the part.

## See also

| | |
|---|---|
| [`Table.pipe`](pipe.md) | Use the same steps for several tables |
| [Apply a house style](../../guide/style.md) | User guide |
| [Save to PDF, Word, RTF and Excel](../../guide/files.md) | User guide |

## Examples

All examples continue with these two tables:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AGE": "Age (years)", "SEX": "Sex"},
)
table = safety.table().add_summary("AGE", stats="mean (sd)").add_count("SEX")
vitals = safety.table(
    advs,
    where={"PARAMCD": ["DIABP", "PULSE"], "AVISIT": ["Baseline", "Week 24"]},
    sections=["PARAM", "AVISIT"],
    labels={"PARAM": "Vital sign", "AVISIT": "Visit", "AVAL": "Value"},
).add_summary("AVAL", stats=["n", "mean (sd)"])
table
```

### `title`

One text for each line. The title is repeated on every page:

```python
table.title("Table 14.1.1", "Demographic data", bold=True)
```

`{SEX}` in a title prints the value of a page column.
[All about titles](https://vthanik.github.io/tabreport/reference/title.html).

### `add_footnote`

Each call adds a note. With `rows` or `columns`, the row, heading or cell gets a mark. A dictionary explains
abbreviations:

```python
(
    table.add_footnote("Age at the first dose.", rows="Age (years), mean (SD)")
    .add_footnote({"SD": "standard deviation"})
)
```

[All about footnotes](https://vthanik.github.io/tabreport/reference/add_footnote.html).

### `column_headings`

A dictionary gives a column another heading. `n=False` leaves out the numbers of subjects, and `n_text` changes their
text:

```python
table.column_headings({"High Dose": "High dose (81 mg)"}, n_text="n = {n}")
```

[All about headings](https://vthanik.github.io/tabreport/reference/column_headings.html).

### `row_labels`

The heading and the look of the first column:

```python
table.row_labels(heading="Characteristic", width="40%")
```

[All about row labels](https://vthanik.github.io/tabreport/reference/row_labels.html).

### `section_headings`

`"row"`, the default, prints the name of a section above its rows. `"column"` prints it in a column of its own:

```python
vitals.section_headings({"PARAM": "row", "AVISIT": "column"})
```

[All about sections](https://vthanik.github.io/tabreport/reference/section_headings.html).

### `cells`

Changes the look or the text of cells. Choose them by `rows`, by `columns`, or by their number with `when`:

```python
table.cells(when={"percent": ">=60"}, bold=True, background="#FFF2CC")
```

`when` looks at the number that is not rounded. `"zero"` and `"missing"` are possible too, for example
`cells(when="missing", text="ND")`. [All about cells](https://vthanik.github.io/tabreport/reference/cells.html).

### `borders`

Name the place of a line, such as `"above headings"`, `"below headings"`, `"between rows"`, `"below table"` or
`"around"`. `visible=False` removes it:

```python
table.borders("between rows", linestyle="dotted", color="gray")
```

[All places and line styles](https://vthanik.github.io/tabreport/reference/borders.html).

### `blank_lines`

By default an empty row stands between two sections and between two blocks. `after` names a column instead:

```python
vitals.blank_lines(after="PARAM")
```

`visible=False` leaves out all empty rows.
[All about empty rows](https://vthanik.github.io/tabreport/reference/blank_lines.html).

### `texts`

Another text instead of a printed one: a row label, a heading, a whole cell or a footnote. Write the printed text
exactly, then your own. An empty text removes a footnote:

```python
table.texts({"F": "Female", "M": "Male"})
```

`decimal_mark=","` prints a decimal comma, 1,5 and not 1.5:

```python
table.texts(decimal_mark=",")
```

- All numbers that the table prints get it, also `<0,001` and our own words, such as `97,5% CI`.
- Two numbers then have a semicolon between them: `45,1; 80,2`.
- Texts of your data stay as they are: `10.5% cream`, and the name of a group such as `0.5`. To change one, write
  `.texts({"0.5": "0,5"})`.
- The `text` column of [`.numbers`](numbers.md) has the comma too, and `value` is still a number. In Excel a cell with
  one number stays a number.
- For all tables of a study, write the step into your theme: `.theme(tr.Theme().texts(decimal_mark=","))`.

Only the two marks are possible:

```{.python .error}
table.texts(decimal_mark=";")
```

[All about texts](https://vthanik.github.io/tabreport/reference/texts.html).

### `no_data`

What a page without records prints, "No data" if you say nothing. `valign="middle"` puts the words in the middle of
the page of a PDF, Word or RTF file:

```{.python .pages}
adae = pd.read_csv("data/adae.csv")
nobody = safety.table(adae.head(0)).add_count("AEDECOD").title("Deaths")
nobody.no_data("No subject died.", valign="middle")
```

`column_headings=False` also leaves out the headings and the lines:

```{.python .pages}
nobody.no_data("No subject died.", valign="middle", column_headings=False)
```

In a real study, nobody may have died yet. Then `where={"AEOUT": "FATAL"}` stops the table, because the value could be a
typing error. Name the value in `levels`, and the table prints your words:

```python
early = adae[adae["AEOUT"] != "FATAL"]
(
    safety.table(early, where={"AEOUT": "FATAL"}, levels={"AEOUT": ["FATAL"]})
    .add_count("AEDECOD")
    .no_data("No subject died.")
)
```

With `pages`, only the pages without records change. A part or a section without records prints the same words below its
heading. Excel, HTML, Markdown and PNG files have no page to fill, so there the words always stand directly below the
headings. The words cannot be empty:

```{.python .error}
nobody.no_data("")
```

[All about tables without data](https://vthanik.github.io/tabreport/reference/no_data.html).

### `theme`

`"clinical"`, the default, is Courier New 9 pt on landscape paper. `"journal"` is Times New Roman 10 pt on upright
paper, without empty rows:

```python
table.theme("journal")
```

You can also write [a theme of your own](https://vthanik.github.io/tabreport/reference/own_theme.html).
[All about themes](https://vthanik.github.io/tabreport/reference/theme.html).

### `page`

Paper, margins in inches, size of the text, and width of the table:

```{.python .pages}
table.page(size="a4", orientation="portrait", margins=1, fontsize=9, width="100%")
```

[All about the page](https://vthanik.github.io/tabreport/reference/page.html).

### `page_header`

Text in the upper margin, on the left, in the center and on the right. `{page}` is the number of the page and `{pages}`
how many there are:

```{.python .pages}
table.page_header(left="Protocol: ABC-123", right="Page {page} of {pages}")
```

[All about page headers](https://vthanik.github.io/tabreport/reference/page_header.html).

### `page_footer`

The same in the lower margin. `{program}` is the name of your program and `{datetime}` the time in UTC:

```{.python .pages}
table.page_footer(left="Draft", right="Confidential")
```

[All about page footers](https://vthanik.github.io/tabreport/reference/page_footer.html).

### `page_breaks`

A page ends where it is full. `keep_together` keeps the rows of a section on one page, and `column_groups` divides a
wide table:

```{.python .pages}
vitals.page_breaks(
    keep_together="AVISIT", column_groups=[["Placebo", "Low Dose"], ["High Dose"]]
)
```

[All about page breaks](https://vthanik.github.io/tabreport/reference/page_breaks.html).

### `save`

The ending of the name chooses the format. One call can write several files:

```{.python .skip}
table.save("table-1.pdf", "table-1.docx", "table-1.rtf", "table-1.xlsx")
```

`.html`, `.md` and `.png` are possible too. `data=True` also saves the printed values and the numbers that are not
rounded as CSV files. [All about files](https://vthanik.github.io/tabreport/reference/save.html).

### Errors

A text that the table does not have:

```{.python .error}
table.texts({"Females": "Women"})
```

A place that no line has:

```{.python .error}
table.borders("under the table")
```
