# Change the look

A table is ready to save without any of the steps on this page. They change its labels, texts, lines, colors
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

What each part is called, and where it stands: [The parts of a table](parts.md).

Each step returns a table, so you can put one after the other. The order of the steps does not matter, with one
exception: of two steps that change the same thing, the last one counts.

| You want to change | Step |
|---|---|
| Title, footnotes | [`title`](../reference/table/look.md#title), [`add_footnote`](../reference/table/look.md#add_footnote) |
| Labels of the columns, N below them | [`column_labels`](../reference/table/look.md#column_labels) |
| Width and look of the row labels | [`row_labels`](../reference/table/look.md#row_labels) |
| The values of a variable in a column of their own | [`level_labels`](../reference/table/look.md#level_labels) |
| Where the labels of sections stand | [`section_labels`](../reference/table/look.md#section_labels) |
| Names of the statistics | [`stat_labels`](../reference/table/look.md#stat_labels) |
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

## Change labels and texts

`column_labels` takes the printed label and the text that you want. `\n` starts a line:

```python
(
    table
    .column_labels({"High Dose": "Drug\n81 mg", "Low Dose": "Drug\n54 mg"})
    .column_labels(row_labels="Characteristic")
)
```

`n=False` leaves the number of subjects out, and `n_text` changes how it is written:

```python
table.column_labels(n_text="n = {n}")
```

`stat_labels` changes the name of a statistic. Write the statistic as in `stats`, then your text:

```python
table.stat_labels({"mean (sd)": "Average (SD)"})
```

`texts` replaces any other text of the table: a cell, a row label or a note. Give the whole text:

```python
table.texts({"Women": "Female", "Men": "Male"})
```

If no cell has this text, the table stops with a message, so a spelling mistake does not go unnoticed.

## Put the names of sections in rows or in columns

`sections=` repeats the rows of a table for each reaction, each visit or each laboratory test. The names of the
sections can stand in rows or in columns. This table has two sections, the reaction and the dose:

```python
diary = pd.read_csv("data/vax_diary.csv")
vaccinated = ts.subject_data(
    pd.read_csv("data/vax_adsl.csv"),
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": ["Vaccine", "Placebo"]},
)
reactions = vaccinated.table(
    diary,
    sections=["REACTION", "DOSE"],
    where={"REACTION": ["Pain", "Redness"]},
    percent_of=ts.WITH_RECORD,
    per_subject={"GRADE": "highest"},
    labels={"REACTION": "Reaction", "DOSE": "Dose"},
).add_count(
    rows={
        "Any grade": {"GRADE": ">=1"},
        "Grade 2 or higher": {"GRADE": ">=2"},
        "Grade 3": {"GRADE": 3},
    }
)
reactions
```

If you say nothing, each name has a row of its own, and the rows below it are indented.
`.section_labels(own_column=True)` prints the names in columns:

```python
reactions.section_labels(own_column=True).column_labels(row_labels="Highest grade")
```

You can choose the place for each section. Here the reaction stands in a row and the dose in a column:

```python
reactions.section_labels(own_column=["DOSE"]).column_labels(row_labels="Highest grade")
```

| | Rows, the default | Columns |
|---|---|---|
| Use it for | Most tables | Listings, and two or more sections with short names |
| A long name, such as "Systolic blood pressure (mmHg)" | Has the whole line | Takes room from the numbers |
| The number of subjects of a section, "Women (N=53)" | Stands below each treatment | Stands after the name, if it is the same for all treatments |
| Width | Narrower | Wider: one more column for each section |
| Length | One more line for each name | Shorter |

If your company always wants columns, write it once in a [theme](#make-a-theme-of-your-own):
`tr.Theme().section_labels(own_column=True)`.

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

## Hide small counts

Some organizations do not allow counts below 11 in a report, because a reader could recognize a person. Print `<11` in
their place:

```python
origin = safety.table(labels={"ETHNIC": "Ethnicity"}).add_count("ETHNIC")
hidden = origin.cells(when={"n": "<11"}, text="<11")
hidden
```

!!! warning "A total can still show the small number"

    Look at Placebo: N is 86 and the second row has 83. So the first row must be 86 - 83 = 3. The package does not check
    this.

Hide a second number too, so that nobody can subtract. Here it is the other row:

```python
hidden.cells(
    rows="Not Hispanic or Latino",
    columns=["Placebo", "Low Dose", "High Dose"],
    text="not shown",
)
```

Check these places as well, before you give the table to others:

- A column for all subjects, or a row for all of them, such as "Any adverse event".
- Another table of the same report with the same subjects.
- The file `...-numbers.csv` of `.save(..., data=True)`. It has all numbers, **also the hidden ones**. Do not send it
  with the table.

## Change lines and empty lines

```python
(
    table
    .borders("above column labels", "below table", linewidth=1.5)
    .borders("between rows", color="lightgray")
    .blank_lines(visible=False)
)
```

`"all"`, `"around"` and `"between columns"` are other places. `visible=False` in `borders` removes a line.

In a table with sections, `blank_lines(after="AVISIT")` puts an empty line after each visit.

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
| The number of subjects only in the text | `.column_labels(n=False)` |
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

For all tables, listings and figures of a study, give it to the subjects. Then no table needs `.theme(ours)`:

```{.python .skip}
safety = safety.theme(ours)
```

[All about it](../reference/subject_data.md#theme-one-look-for-the-whole-study).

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

Give the statistics that all tables share a name of their own:

```python
HOUSE_STATS = ["n", "mean (sd)", "median", "min, max"]
safety.table().add_summary("BMIBL", stats=HOUSE_STATS).pipe(house_style)
```

Save the function, the theme and the list in a module, for example `house.py`, so that the whole team can import
them:

```{.python .skip}
from house import HOUSE_STATS, house_style
```
