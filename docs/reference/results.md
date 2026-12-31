# The `Result` object

All functions for tables return a `Result`. Use its properties and methods to print the table,
to save it, and to get the numbers behind it. The numbers are rounded only when they are
printed.

| | |
|---|---|
| `table`, `print(table)` | Show the table in a notebook, or as plain text |
| `tr.Report(table)` | Create a report page. See [Save to PDF, Word and RTF](../guide/files.md) |
| `table.gt()` | Convert it to a `great_tables` object |
| `table.plot()` | Draw the [figure](plot/index.md) of the table |
| `table.frame` | Data frame with the printed text of each cell |
| `table.numbers` | Data frame with all numbers, not rounded |
| `table.tables` | All data frames of the analysis, such as the survival curve |
| `table.notes` | Notes below the table |
| `table.cell("Mean (SD)", "Men")` | Text of one cell |
| `table.rows_behind("65 or older", "Men")` | Rows of your data that a cell counts |

[Extract results](../guide/numbers.md) in the user guide shows how to use them.

## Properties and methods

<div class="parameters" markdown>

`table`
:   In a notebook, the name of the table in the last line of a cell shows it. A script shows
    nothing until you print or save the table.

    Methods such as `.stats()` return a new table and do not change the original one. Assign the
    result to a name, for example `table = table.stats("mean (sd)")`.

    [See the example](#table-show-it-in-a-notebook)

`print(table)`
:   Prints the table with its notes as plain text, for a terminal or a log file.

    [See the example](#printtable-print-it-as-text)

`tr.Report(table)`
:   Creates a page with the package `tabreport`. It adds titles, footnotes, a page header and
    page breaks. Its `.save()` method writes a PDF, Word or RTF file, depending on the extension.

    [See the example](#trreporttable-a-report-page)

`table.gt()`
:   Returns the table as a `great_tables.GT` object, for a web page or for special formatting such as
    colored cells. Call the methods of this package first, because the result has only the methods
    of `great_tables`.

    [See the example](#tablegt-style-it-in-great_tables)

`table.plot()`
:   Draws the figure that matches the table.

    - A table of [`ts.survival`](survival.md): Kaplan-Meier curves, also after `.compare()`.
    - Any other table with `.compare()` and a confidence interval, a table with `.subgroups()`, or from
      [`ts.model`](model.md): a forest plot.
    - Other tables have no figure and raise an error. Use a function of [`ts.plot`](plot/index.md)
      with your data instead.

    Curves accept `one_minus` and `compare`, for example `table.plot(one_minus=True)`. A forest plot
    accepts `measure`, `line` and `favors`. The table knows all else already. To change the figure, call
    the [method of a part](figure.md) after `.plot()`, for example `table.plot().grid(axis="x")`.

    [See the example](#tableplot-the-figure-of-the-table)

`table.frame`
:   The table as a data frame. Each row is a row of the table, and each cell is a string with the
    printed text. It is a property, so write it without parentheses.

    - `label`: the row label. After [`.headings("column")`](headings.md) or `"repeat"`, the columns
      `label_1`, `label_2` and so on take its place.
    - `indent_level`: the indentation of the label. 0 is a heading, 1 a row below it.
    - One column for each column of the table, named after its heading. With two levels of headings,
      the name has both, for example `"Placebo | F"`.

    Use it to export the table, for example to a CSV file. For calculations, use `table.numbers`,
    because these numbers are rounded.

    [See the example](#tableframe-a-data-frame-with-text)

`table.numbers`
:   A data frame with one row for each number of the table, not rounded. Use it to check a table or
    for further calculations.

    - `table`: function or method that calculated the number, such as `"summary"`, `"compare"` or
      `"p_values"`.
    - `column`, `level`: the column of your data, and the category. `level` is empty for a numeric
      column, because it has no categories.
    - `within`: the block, if the table was made with `within`.
    - `group`, `versus`: the group, and for a comparison the reference group.
    - `statistic`: name of the statistic, such as `"mean"`, `"sd"` or `"p"`. A confidence interval
      has two rows, `"mean ci low"` and `"mean ci high"`.
    - `value`, `text`: the exact number, and the text in the table.
    - `count`, `out_of`: numerator and denominator of a percent.
    - `method`, `confidence`: method of an interval or a p-value, and the confidence level.

    [See the example](#tablenumbers-every-number-not-rounded)

`table.tables`
:   All data frames of the analysis, by name. Some analyses produce more than the table shows, such
    as every step of a survival curve.

    - `table.tables`: prints the list with the name of each data frame, its content and its number of
      rows. For a data frame marked `not made`, the list says how to get it.
    - `table.tables["tests"]`: returns one of them.
    - `[*table.tables]`: returns the names only.

    The names of SAS and R, such as `"ParameterEstimates"`, raise an error that gives the name used here.

    `"numbers"` is always available and equal to `table.numbers`. `.compare()` adds `"comparisons"`,
    `.p_values()` adds `"tests"`, and `.subgroups()` adds `"subgroups"`.

    [See the example](#tabletables-all-parts-of-the-table)

`table.notes`
:   The notes below the table as a tuple of strings: excluded subjects, and the methods used. To change
    them, use [`.texts()`](texts.md). To add a footnote, use `.footnote()` of `tr.Report(table)`.

    [See the example](#tablenotes-the-notes)

`table.cell()`
:   Returns the text of one cell, for example to quote it in a report. If the data change, the text
    changes too.

    - The first argument is the row label as printed, for example `"Mean (SD)"`.
    - The second is the column heading, for example `"Men"`. You can leave it out if the table has a
      single column.
    - If several rows have the same label, put the label of the row above in front, separated by
      ` > `, for example `"Age (years) > Mean (SD)"`.
    - Columns with comparisons and p-values have names too, such as `"Women minus Men"` or `"p"`.
      They are the column names of `table.frame`.

    [See the example](#tablecell-one-cell-for-a-sentence)

`table.rows_behind()`
:   Returns the rows of your data that a cell counts, with all their columns. Use it to look up the
    subjects behind an unexpected number. It takes the same arguments as `table.cell()`.

    For a mean or a median, these are all rows of the group. For a table of [`ts.counts`](counts.md), they
    are the events, so a subject can have several. Columns with comparisons and p-values have no rows of
    their own, and neither has a table after `.subgroups()`.

    [See the example](#tablerows_behind-the-rows-behind-a-cell)

</div>

### pandas and Polars

The data frames have the type of your input. If you pass a pandas data frame, you get pandas
data frames, and the same for Polars. This applies to `table.frame`, `table.numbers`, the data
frames in `table.tables` and the result of `table.rows_behind()`.

[See the example](#polars-in-polars-out)

## Examples

`lung` contains 228 patients with advanced lung cancer, one row each.

```python
import pandas as pd
import tabsummary as ts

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

### `table`: show it in a notebook

In a notebook, the name of the table is enough:

```python
table = people.summary(["age", "ecog"]).p_values()
table
```

### `print(table)`: print it as text

```python
print(table)
```

### `tr.Report(table)`: a report page

`tabreport` writes PDF, Word and RTF files. Titles and footnotes are methods of the report:

```python
import tabreport as tr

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

A table with the time to an event draws survival curves:

```python
survival = people.survival(time="days", event={"died": 1})
survival.plot()
```

A table with comparisons, subgroups or a model draws a [forest plot](plot/forest.md):

```python
survival.compare("Men").subgroups("ecog").plot(favors=("Women better", "Men better"))
```

```python
model = people.model(
    kind="cox", time="days", event={"died": 1}, predictors=["sex", "age", "weight_loss"]
)
model.plot()
```

### `table.frame`: a data frame with text

Each cell contains the printed text. `indent_level` is the indentation of the row label:

```python
table.frame
```

```{.python .skip}
table.frame.to_csv("table-1.csv", index=False)
```

### `table.numbers`: every number, not rounded

`value` is the exact number, and `text` is what the table prints. Select rows as in any data
frame:

```python
numbers = table.numbers
numbers.loc[numbers["statistic"] == "mean", ["column", "group", "value", "text"]]
```

All columns of the data frame. A column that does not apply to a table is empty:

```python
ts.summary(lung, ["age"], by="sex").stats("mean (sd)").numbers.dropna(axis=1, how="all")
```

### `table.tables`: all parts of the table

The list shows the name of each data frame, its content and its number of rows:

```python
survival.tables
```

Select one by its name:

```python
survival.tables["curve"].head(3)
```

The tests with their statistic and degrees of freedom:

```python
table.tables["tests"]
```

### `table.notes`: the notes

```python
table.notes
```

### `table.cell()`: one cell for a sentence

Row label first, then the group:

```python
table.cell("Mean (SD)", "Men")
```

```python
f"The men were {table.cell('Mean (SD)', 'Men')} years old."
```

If several rows have the same label, put the label of the row above in front, separated by ` >
`:

```python
table.cell("Age (years) > Mean (SD)", "Women")
```

Columns with comparisons have names too. `table.frame` shows them:

```python
table.cell("ECOG score", "p")
```

### `table.rows_behind()`: the rows behind a cell

The rows of your data that a cell counts, with the same arguments as `.cell()`:

```python
table.rows_behind("ECOG score > 3", "Men")
```

### Polars in, Polars out

Read the file with Polars. Everything else stays the same:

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

`.frame` is now a Polars data frame:

```python
table_polars.frame
```

So is `.numbers`, and you can use `filter` and `select`:

```python
table_polars.numbers.filter(pl.col("statistic") == "mean").select(
    "column", "group", "value", "text"
)
```

The same applies to each data frame in `.tables`:

```python
table_polars.tables["tests"].select("column", "method", "statistic", "df", "p_value")
```

To continue with pandas, convert it with `.to_pandas()`:

```python
table_polars.frame.to_pandas().head(3)
```

### Errors

A row label that does not exist. The message lists the available ones:

```{.python .error}
table.cell("Average", "Men")
```

A name that does not exist in `.tables`:

```{.python .error}
table.tables["curve"]
```
