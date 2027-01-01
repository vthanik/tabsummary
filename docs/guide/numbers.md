# Get the numbers, or bring your own

Every number of a table is available in Python: all values without rounding, the way one cell was
calculated, and the records behind it. The other direction works too. If you calculate elsewhere, this
package prints your numbers.

```python
import pandas as pd
import tabreport as tr
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
table = (
    ts.table(
        lung,
        id="row",
        columns="sex",
        labels={"age": "Age (years)", "ecog": "ECOG score", "sex": "Sex"},
        levels={"ecog": [0, 1, 2, 3]},
    )
    .add_summary("age")
    .add_count("ecog")
    .add_comparison("p-value")
)
table
```

## Get all numbers without rounding

`.numbers` is a data frame with one row for each number:

```python
numbers = table.numbers
numbers[["row", "group", "statistic", "value", "text"]].head(8)
```

Filter by `row` to get the numbers of one printed row. Write it as it prints, with the headings above it and ` > `
between them:

```python
numbers[numbers["row"] == "ECOG score, n (%) > 2"]
```

| Column | Meaning |
|---|---|
| `page` | The page, for example `Sex: Women`. Empty in a table without pages |
| `kind` | The kind of number, for example `summary`, `count`, `rate` or `comparison` |
| `row` | The printed row with the headings above it, for example `ECOG score, n (%) > 2` |
| `column`, `level` | The column of your data, and its value. `level` is empty for a numeric column such as `age` |
| `within` | The section or the class above the row |
| `group`, `versus` | The column of the table, and what it is compared with. Two headings stand in one text, `Drug \| F` |
| `statistic` | For example `mean`, `n`, `percent` or `p` |
| `value`, `text` | The number without rounding, and as it is printed |
| `count`, `out_of` | The two numbers behind a percent |
| `method`, `confidence` | The method of an interval or a test, and its confidence level |

Use `.numbers` to compare the table with the results of a second programmer, or to write a result into a
sentence:

```python
men = numbers[(numbers["row"] == "Age (years) > Mean (SD)") & (numbers["group"] == "Men")]
text = men.set_index("statistic")["text"]
f"The men were {text['mean']} years old (SD {text['sd']})."
```

The sentence then follows the data, and nobody copies a result by hand.

## Ask how a cell was calculated

`.explain` takes the row and the column, as they are printed:

```python
table.explain("Mean (SD)", "Men")
```

If two rows have the same text, write the heading first, then `>`:

```python
cell = table.explain("ECOG score > 2", "Men")
cell
```

`.records` holds the rows of the data behind the cell:

```python
cell.records.head()
```

A comparison is explained too, with its test:

```python
table.explain("ECOG score", "p-value")
```

For a table with pages, write the page first, for example `"Sex: Women > Rash"`. For a column below
another one, write both: `"Drug > Grade 1"`.

## Get the printed table as a data frame

`tr.Report(table).frame` has the rows and columns as they are printed, all as text:

```python
tr.Report(table).frame.head(4)
```

To write it to a file, use `data=True` when you save: [Save the numbers beside the
table](files.md#save-the-numbers-beside-the-table).

## Print numbers that you calculated elsewhere

Results can come from another program or from a published article. Put them in a data frame with one row for
each cell of the table, and one column for each number. `ts.table()` without data starts an empty table, and
`add_numbers` fills it:

```python
relapse = pd.DataFrame({
    "quartile": ["Q1", "Median", "Q3"] * 2,
    "arm": ["Drug"] * 3 + ["Placebo"] * 3,
    "estimate": [4.1, 9.8, 17.2, 2.9, 6.4, 11.8],
    "low": [3.2, 8.1, 14.0, 2.2, 5.1, 9.9],
    "high": [5.3, 11.6, None, 3.6, 7.9, 14.4],
})

ts.table().add_numbers(
    relapse,
    rows="quartile",
    columns="arm",
    stats="{estimate:.1f} ({low:.1f}, {high:.1f})",
)
```

| Argument | Meaning |
|---|---|
| `rows` | The column with the text of the rows |
| `columns` | The column that says in which column of the table a number stands |
| `stats` | What stands in a cell, with the names of your columns in braces. `:.1f` prints one decimal |

Nothing is calculated, only the decimals change. A missing number prints `NE`, not estimable. A note says
that the numbers were calculated elsewhere.

### Put rows inside rows

Name two columns in `rows`. The second one stands inside the first:

```python
terms = pd.DataFrame({
    "class": ["Skin", "Skin", "Skin", "Skin", "Heart", "Heart"],
    "term": ["Itching", "Itching", "Rash", "Rash", "Palpitations", "Palpitations"],
    "arm": ["Drug", "Placebo"] * 3,
    "n": [25, 8, 14, 8, 3, 1],
    "percent": [34.7, 9.3, 19.4, 9.3, 4.2, 1.2],
})

(
    ts.table()
    .add_numbers(
        terms, rows=["class", "term"], columns="arm", stats="{n:.0f} ({percent:.1f})"
    )
    .column_headings(n={"Drug": 72, "Placebo": 86})
)
```

`column_headings(n=...)` prints the number of subjects below each heading.

### Add them to a table that is calculated here

Give the numbers to a table with data, and they stand below its rows. `columns` needs the same values as the
columns of the table:

```python
quality = pd.DataFrame({
    "row": ["Quality of life, adjusted mean"] * 2,
    "sex": ["Men", "Women"],
    "mean": [61.4, 63.9],
    "se": [1.8, 2.1],
})

table.add_numbers(quality, rows="row", columns="sex", stats="{mean:.1f} ({se:.2f})")
```

The note names the rows that come from outside. In `.numbers`, their column `kind` says `number`.

## Print a finished data frame

If your program already makes the whole table, one row of the data for each row on paper, you need only
`tabreport`. `tr.Report` prints what the data frame holds:

```python
finished = pd.DataFrame({
    "label": ["Any adverse event", "Serious", "Fatal"],
    "placebo": ["65 (75.6)", "0", "2 (2.3)"],
    "drug": ["68 (94.4)", "1 (1.4)", "0"],
})

own = (
    tr.Report(finished, row_labels="label")
    .column_headings({"placebo": "Placebo", "drug": "Drug"}, n={"Placebo": 86, "Drug": 72})
    .title("Table 1", "Overview of adverse events")
)
own
```

It has the same steps for the look, the page and the files as every table here. This way is more work: you
write the percentages, the brackets and the rounding, and the report cannot explain a cell. Choose it if the
numbers must come from a program that is already validated.

If the rows have headings, name their column in `sections`:

```python
frame = pd.DataFrame({
    "class": ["Skin", "Skin", "Heart"],
    "term": ["Itching", "Rash", "Palpitations"],
    "Placebo": [8, 8, 1],
    "Drug": [25, 14, 3],
})
tr.Report(frame, row_labels="term", sections="class")
```

If the labels already stand in one column, `indent` names a column that says how far each label is
indented: 0, 1 or 2.

## All arguments

- [`.numbers`](../reference/table/numbers.md)
- [`.explain`](../reference/table/explain.md)
- [`add_numbers`](../reference/table/add_numbers.md)
