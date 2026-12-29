# What comes out

A result is a table that you can look at, change, and take apart. Nothing in it is rounded until it
prints.

| | |
|---|---|
| `table` | In a notebook you see the table. `print(table)` gives it as text |
| `tr.Report(table)` | [PDF, Word and RTF](../guide/files.md) |
| `table.gt()` | A `great_tables` table, to style it further |
| `table.plot()` | [The figure](plot/index.md), for survival, comparisons, subgroups and models |
| `table.frame` | The table as a data frame, with text in every cell |
| `table.numbers` | Every number, not rounded, one in each row |
| `table.tables` | The list of everything inside. `table.tables["curve"]` takes one |
| `table.notes` | The notes below the table |
| `table.cell("Mean (SD)", "Men")` | The text of one cell |
| `table.rows_behind("65 or older", "Men")` | The rows of your data that a cell counts |

[Examples for each one](../guide/numbers.md)

## What each one gives

<div class="parameters" markdown>

`table`
:   In a notebook, the name of the table alone in a cell shows it. In a script nothing happens
    until you print or save it.

    Every step, such as `.stats()`, gives a new table and leaves the old one as it was. Keep the
    new one under a name: `table = table.stats("mean (sd)")`.

    [See the example](#table-look-at-it)

`print(table)`
:   The table as plain text, with its notes. Use it in a terminal or in a log. A wide table needs a
    wide window.

    [See the example](#printtable-the-table-as-text)

`tr.Report(table)`
:   A page from the package `tabular_report`, for a file that you send to others. It adds what a
    table does not have by itself: titles, footnotes, a page header, page breaks. Its `.save()`
    makes PDF, Word and RTF, and the ending of the name says which one.

    [See the example](#trreporttable-a-page-with-a-title)

`table.gt()`
:   The same table as an object of `great_tables`. Take it if you want a web page or an own style,
    with colors for some cells. All steps after `.gt()` are those of `great_tables`, so make the
    statistics and p-values before it.

    [See the example](#tablegt-style-it-in-great_tables)

`table.plot()`
:   The figure that belongs to the table.

    - A table of [`ts.survival`](survival.md) draws its curves.
    - A table with `.compare()` and an interval, with `.subgroups()`, or from
      [`ts.model`](model.md), draws a forest plot.
    - Another table has no figure of its own, and the call stops. Use [`ts.plot`](plot/index.md)
      with your data.

    In the brackets you can write all words of [`ts.plot.survival`](plot/survival.md) or
    [`ts.plot.forest`](plot/forest.md).

    [See the example](#tableplot-the-figure-of-the-table)

`table.frame`
:   The table as a data frame, one row for each line, and each cell is the text that prints. There
    are no brackets behind it.

    - `label`: the name of the line.
    - `indent_level`: how far the line stands to the right. 0 is a heading, 1 is a line below it.
    - One column for each column of the table, with its heading as the name. With two headings the
      name is `"Placebo | F"`.

    Use it to save a CSV file, or to put the table into another program. Do not calculate with it,
    because the numbers are rounded text. For that take `table.numbers`.

    [See the example](#tableframe-a-data-frame-with-text)

`table.numbers`
:   A data frame with one row for each number of the table, not rounded. Use it to check a table,
    to draw your own figure, or to calculate further. No brackets behind it.

    - `table`: which step made the number, `"summary"`, `"compare"` or `"p_values"`, for example.
    - `column`, `level`: the column of your data, and its value if it is a category.
    - `within`: the block, if you used `within=`.
    - `group`, `versus`: the group, and for a comparison the group that it is compared with.
    - `statistic`: what it is, such as `"mean"`, `"sd"` or `"p"`. The limits of an interval are two
      rows, `"mean ci low"` and `"mean ci high"`.
    - `value`: the exact number. `text`: what the table prints.
    - `count`, `out_of`: for a percent, the two counts behind it.
    - `method`, `confidence`: how an interval or a p-value was calculated, and 0.95 for a 95%
      interval.

    [See the example](#tablenumbers-every-number-not-rounded)

`table.tables`
:   All data frames inside the result. Some results know more than one table can show, for example
    every step of a survival curve.

    - `table.tables`: the list, with the name of each one, its number of rows, and how SAS and R
      call it. A line "not made" says what to write to get it.
    - `table.tables["tests"]`: one of them. The name stands in square brackets.
    - `[*table.tables]`: only the names.

    `"numbers"` is always there and is the same as `table.numbers`. `"comparisons"` comes with
    `.compare()`, `"tests"` with `.p_values()`, `"subgroups"` with `.subgroups()`.

    [See the example](#tabletables-everything-inside)

`table.notes`
:   The notes below the table, one text for each: who was counted, and which methods were used. You
    cannot change them here. To write your own footnotes, use `.footnote()` of `tr.Report(table)`.

    [See the example](#tablenotes-the-notes-below-the-table)

`table.cell()`
:   The text of one cell, for a sentence in your article. If the data change, the sentence changes
    too.

    - The first text is the name of the row as it prints: `"Mean (SD)"`.
    - The second is the heading of the column: `"Men"`. A table with only one column does not need
      it.
    - If two rows have the same name, write the row above in front, with ` > ` between them:
      `"Age (years) > Mean (SD)"`.
    - A comparison and a p-value have a name too, such as `"Women minus Men"` or `"p"`. The names
      stand above the columns of `table.frame`.

    [See the example](#tablecell-one-cell-for-a-sentence)

`table.rows_behind()`
:   The rows of your data that a cell counts, with all their columns. Use it to look at the people
    behind a surprising number. The row and the group are written as in `table.cell()`.

    A column with a comparison or a p-value has no rows of its own, so name a group.

    [See the example](#tablerows_behind-the-people-in-a-cell)

</div>

### pandas and Polars

You put in a table of pandas and get tables of pandas back. You put in a table of Polars and get
tables of Polars back. This is true for `table.frame`, `table.numbers`, each table in
`table.tables`, and the rows of `table.rows_behind()`. The numbers are the same.

[See the example](#polars-in-polars-out)

## Examples

The data are 228 patients with advanced lung cancer, one row for each.

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("data/lung.csv")
people = ts.subject_data(
    lung,
    id="patient",
    by="sex",
    levels={"ecog": [0, 1, 2, 3], "sex": ["Men", "Women"]},
    labels={
        "age": "Age (years)",
        "ecog": "ECOG score",
        "days": "Survival (days)",
        "sex": "Sex",
        "weight_loss": "Weight loss",
    },
)
```

### `table`: look at it

In a notebook the name alone shows the table:

```python
table = people.summary(["age", "ecog"]).p_values()
table
```

### `print(table)`: the table as text

```python
print(table)
```

### `tr.Report(table)`: a page with a title

`tabular_report` makes PDF, Word and RTF. Titles and footnotes are steps of the report:

```python
import tabular_report as tr

report = tr.Report(table).title("Table 1", "Patients with advanced lung cancer")
report
```

```{.python .skip}
report.save("table-1.pdf", "table-1.docx", "table-1.rtf")
```

### `table.gt()`: style it in `great_tables`

```python
table.gt().tab_header("Patients with advanced lung cancer")
```

### `table.plot()`: the figure of the table

Time to an event gives curves:

```python
survival = people.survival(time="days", event={"died": 1})
survival.plot()
```

A comparison, subgroups and a model give a forest plot:

```python
survival.compare("Men").subgroups("ecog").plot()
```

```python
model = people.model(
    kind="cox", time="days", event={"died": 1}, predictors=["sex", "age", "weight_loss"]
)
model.plot()
```

### `table.frame`: a data frame with text

What you see, cell by cell. `indent_level` says how far a row is moved to the right:

```python
table.frame
```

```{.python .skip}
table.frame.to_csv("table-1.csv", index=False)
```

### `table.numbers`: every number, not rounded

`value` is exact, and `text` is what the table prints. Take the rows you need as in any data frame:

```python
numbers = table.numbers
numbers.loc[numbers["statistic"] == "mean", ["column", "group", "value", "text"]]
```

These are all columns. One that a table does not need is empty.

```python
ts.summary(lung, ["age"], by="sex").stats("mean (sd)").numbers.dropna(axis=1, how="all")
```

### `table.tables`: everything inside

The list has a name for each part, and how SAS and R call it:

```python
survival.tables
```

One of them is a data frame:

```python
survival.tables["curve"].head(3)
```

Tests are there with their statistic and degrees of freedom:

```python
table.tables["tests"]
```

### `table.notes`: the notes below the table

```python
table.notes
```

### `table.cell()`: one cell for a sentence

The name of the row, then the name of the group:

```python
table.cell("Mean (SD)", "Men")
```

```python
f"The men were {table.cell('Mean (SD)', 'Men')} years old."
```

If two rows have the same name, write the row above it in front, with `>`:

```python
table.cell("Age (years) > Mean (SD)", "Women")
```

The other columns have a name too. `table.frame` shows them:

```python
table.cell("ECOG score", "p")
```

### `table.rows_behind()`: the people in a cell

The rows of your data that a cell counts. The names are the same as in `.cell()`:

```python
table.rows_behind("ECOG score > 3", "Men")
```

### Polars in, Polars out

Read the file with Polars, and write the rest as before:

```python
import polars as pl

lung_polars = pl.read_csv("data/lung.csv")
table_polars = ts.summary(
    lung_polars,
    {"age": "Age (years)", "ecog": "ECOG score"},
    by="sex",
    levels={"ecog": [0, 1, 2, 3]},
).p_values()
table_polars
```

`.frame` is a data frame of Polars now, with the text of each cell:

```python
table_polars.frame
```

`.numbers` too. So the next step is written as in Polars, with `filter` and `select`:

```python
table_polars.numbers.filter(pl.col("statistic") == "mean").select(
    "column", "group", "value", "text"
)
```

And so is every table in `.tables`:

```python
table_polars.tables["tests"].select("column", "method", "statistic", "df", "p_value")
```

If you need pandas for the next step, change it with `.to_pandas()`:

```python
table_polars.frame.to_pandas().head(3)
```

### When something is wrong

A row that is not there. The message shows the names:

```{.python .error}
table.cell("Average", "Men")
```

A name that is not in `.tables`:

```{.python .error}
table.tables["curve"]
```
