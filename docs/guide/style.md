# Change the look

A table is ready to save without any of the steps on this page. They change its headings, texts, lines, colors
and decimals. A step for the look never changes how a number is calculated.

```python
import pandas as pd
import tabreport as tr
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={
        "TRT01A": ["Placebo", "Low Dose", "High Dose"],
        "SEX": {"Women": "F", "Men": "M"},
    },
    labels={"AGE": "Age (years)", "BMIBL": "BMI", "SEX": "Sex"},
)
table = (
    safety.table()
    .add_summary("AGE", "BMIBL", stats=["mean (sd)", "median"])
    .add_count("SEX")
    .title("Table 1", "Baseline characteristics", "Safety population")
)
table
```

Each step returns a table, so you can put one after the other. The order of the steps does not matter, with one
exception: of two steps that change the same thing, the last one counts.

| You want to change | Step |
|---|---|
| Title, footnotes | [`title`](../reference/table/look.md#title), [`add_footnote`](../reference/table/look.md#add_footnote) |
| Headings of the columns, N below them | [`column_headings`](../reference/table/look.md#column_headings) |
| Heading and width of the row labels | [`row_labels`](../reference/table/look.md#row_labels) |
| Where the headings of sections stand | [`section_headings`](../reference/table/look.md#section_headings) |
| Color, font style and place of cells | [`cells`](../reference/table/look.md#cells) |
| Lines, empty lines | [`borders`](../reference/table/look.md#borders), [`blank_lines`](../reference/table/look.md#blank_lines) |
| Any text of the table | [`texts`](../reference/table/look.md#texts) |
| The words on a page without records | [`no_data`](../reference/table/look.md#no_data) |
| Decimals | [`precision`](../reference/table/precision.md) |
| Paper, size of the text, page numbers | [`page`](../reference/table/look.md#page), [`page_header`](../reference/table/look.md#page_header), [`page_footer`](../reference/table/look.md#page_footer) |
| Everything at once | [`theme`](../reference/table/look.md#theme) |

## Write titles and footnotes

Each text is one line. A footnote with `rows` or `columns` gets a mark at this row or column. A dictionary
explains abbreviations, and this line is always the last one:

```python
(
    table
    .add_footnote("Weight divided by the square of the height.", rows="BMI")
    .add_footnote({"BMI": "body mass index", "SD": "standard deviation"})
    .add_footnote("Source: ADSL.")
)
```

Name the row as it is printed, here `BMI`.

## Change headings and texts

`column_headings` takes the printed heading and the text that you want. `\n` starts a line:

```python
(
    table
    .column_headings({"High Dose": "Drug\n81 mg", "Low Dose": "Drug\n54 mg"})
    .row_labels("Characteristic")
)
```

`n=False` leaves the number of subjects out, and `n_text` changes how it is written:

```python
table.column_headings(n_text="n = {n}")
```

`texts` replaces any other text of the table: a cell, a row label or a note. Give the whole text:

```python
table.texts({"Mean (SD)": "Average (SD)"})
```

If no cell has this text, the table stops with a message, so a spelling mistake does not go unnoticed.

## Color cells

`cells` takes `rows`, `columns` or `when` to say which cells, and then how they look:

```python
(
    table
    .cells(columns="High Dose", background="#F2F2F2")
    .cells(rows="Sex", bold=True)
    .cells(when={"percent": ">=60"}, color="firebrick")
)
```

Name the number that you mean: `n` or `percent` in a cell with "n (%)", and `mean` or `sd` in "mean (SD)". `when`
looks at the number behind the cell, without rounding. Many readers print in black and white, so do not
let a color be the only sign: say in a footnote what it means, or add `bold=True`.

`visible=False` hides rows or columns. `align="decimal"` puts the decimal points below each other in any font.

## Change lines and empty lines

```python
(
    table
    .borders("above headings", "below table", linewidth=1.5)
    .borders("between rows", color="lightgray")
    .blank_lines(visible=False)
)
```

`"all"`, `"around"` and `"between columns"` are other places. `visible=False` in `borders` removes a line.

In a table with sections, `section_headings("column")` prints the headings in a column of their own, and
`blank_lines(after="AVISIT")` puts an empty line after each visit.

## Choose a theme

A theme sets the whole look. There are two:

| | `"clinical"`, the default | `"journal"` |
|---|---|---|
| Font | Courier New, 9 points | Times New Roman, 10 points |
| Paper | Landscape | Portrait |
| Lines | Three | Three |
| Empty lines between blocks | Yes | No |
| P-values | Three decimals: `0.235` | Two decimals: `0.23`. Three below 0.10: `0.049` |

```{.python .pages}
table.add_comparison("p-value").theme("journal")
```

A theme lies below all other steps, wherever you write it. A step that says something else wins, for example
`.theme("journal").page(orientation="landscape")`.

## Prepare a table for a journal

No theme has the name of a journal, because the rules differ and change. Read the instructions for authors.
This is what journals often ask for:

| They ask for | You write |
|---|---|
| A real table that they can edit | `.save("table-1.docx")` |
| One file for each table | One `.save()` for each table |
| Abbreviations below the table | `.add_footnote({"SD": "standard deviation"})` |
| The number of subjects only in the text | `.column_headings(n=False)` |
| Balance between the groups instead of p-values | `.add_comparison("standardized difference", to="Placebo")` |
| The width of one column | `.page(width="89mm")` |
| Figures with 600 dots per inch | `.save("figure-1.docx", dpi=600)` |

```{.python .pages}
article = (
    table
    .add_comparison("standardized difference", to="Placebo", groups="High Dose")
    .add_footnote({"BMI": "body mass index", "SD": "standard deviation"})
    .theme("journal")
)
article.save("table-1.docx", "table-1.pdf", "table-1.rtf", "table-1.xlsx")
article
```

[A complete example](../examples/table-one-journal.md) has its files. For figures, `.theme("journal")` sets the
same font: [Figures](figures.md).

## Make a theme of your own

Most teams have a standard look. `tr.Theme()` has the same steps. Write it once, and use it for all tables:

```{.python .pages}
ours = (
    tr.Theme()
    .font("Arial", fontsize=9)
    .page(size="a4")
    .title(align="left", bold=True)
    .page_header(right="Page {page} of {pages}")
)
table.theme(ours)
```

`tr.Theme("journal")` starts from the theme for a journal. The words of a title and the names of rows belong to
one table, so they cannot stand in a theme.

## Use one function for the whole study

A standard also has statistics and decimals, such as four decimals for a p-value. Write them as a function that
takes a table and returns it. `.pipe()` applies the function within the chain:

```python
def house_style(table):
    return (
        table
        .theme(ours)
        .precision(mean=".1f", sd=".2f", percent=".1f", p=".4f")
        .page_footer(left="Study ABC-123")
    )


(
    safety.table()
    .add_summary("AGE", stats="mean (sd)")
    .add_comparison("p-value")
    .pipe(house_style)
)
```

A step after `.pipe(house_style)` changes a single table.

The statistics that all tables share fit in a variable:

```python
HOUSE_STATS = ["n", "mean (sd)", "median", "min, max"]
safety.table().add_summary("BMIBL", stats=HOUSE_STATS).pipe(house_style)
```

Save the function, the theme and the list in a module, for example `house.py`, so that the whole team can import
them:

```{.python .skip}
from house import HOUSE_STATS, house_style
```
