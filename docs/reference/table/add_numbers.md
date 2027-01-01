{{signature}}

Use it for results of SAS or R, for numbers of a publication, and for a statistic that this package does not have.
The numbers stand beside rows that are calculated here, or alone in a table that starts with `ts.table()`.

## See also

| | |
|---|---|
| [`table`](../table.md) | Start a table |
| [`Table.numbers`](numbers.md) | Which numbers were calculated outside |
| [`Table.column_headings`](look.md#column_headings) | Write N below the headings of finished numbers |
| [Tables from finished numbers](../../guide/numbers.md) | User guide |

## Parameters

`frame`
:   Data frame with one row for each cell of the table, and a column for each number. A cell that has no row stays
    empty, and a missing number prints NE.

    If the table has `sections`, `pages` or `subgroups`, the frame needs their columns too, with the same names.
    For subgroups, the rows for all subjects have an empty cell in this column.

`rows`
:   Column with the text of the rows, for example `rows="label"`. Needed. Of two columns, for example
    `rows=["status", "reason"]`, the second stands inside the first. If the second is empty, the numbers belong to
    the row of the first.

    The rows keep the order of the frame.

`columns`
:   Column that says in which column of the table a number stands, for example `columns="arm"`. Its values are the
    headings of the table, such as `"Placebo"`. Not needed if it has the same name as in the table, or if each
    row of the frame is a whole row of the table.

`stats`
:   What stands in a cell, with your columns in braces, for example `"{mean:.1f} ({sd:.2f})"`. `:.1f` prints one
    decimal. Needed.

    - A list gives one row for each text.
    - A dictionary has your labels, for example `{"Mean (SD)": "{mean:.1f} ({sd:.2f})"}`.

    With `ts.table(columns="statistics")` each entry becomes a column.

## Examples

```python
import pandas as pd
import tabsummary as ts

results = pd.DataFrame({
    "quartile": ["Q1", "Median", "Q3"] * 2,
    "arm": ["Drug"] * 3 + ["Placebo"] * 3,
    "estimate": [4.1, 9.8, 17.2, 2.9, 6.4, 11.8],
    "low": [3.2, 8.1, 14.0, 2.2, 5.1, 9.9],
    "high": [5.3, 11.6, 21.5, 3.6, 7.9, 14.4],
})
```

### A table of finished numbers

```python
(
    ts.table()
    .add_numbers(
        results,
        rows="quartile",
        columns="arm",
        stats="{estimate:.1f} ({low:.1f}, {high:.1f})",
    )
    .column_headings(n={"Drug": 96, "Placebo": 86})
    .title("Months to relapse, with 95% confidence interval")
)
```

### `rows=`: two columns

```python
left = pd.DataFrame({
    "status": ["Completed", "Discontinued", "Discontinued", "Discontinued"] * 2,
    "reason": ["", "", "Adverse event", "Other"] * 2,
    "arm": ["Placebo"] * 4 + ["High Dose"] * 4,
    "n": [58, 28, 8, 20, 27, 45, 35, 10],
    "percent": [67.4, 32.6, 9.3, 23.3, 37.5, 62.5, 48.6, 13.9],
})
ts.table().add_numbers(
    left, rows=["status", "reason"], columns="arm", stats="{n} ({percent:.1f})"
)
```

### One column for each statistic

Without `columns=`, each row of the frame is a row of the table:

```python
model = pd.DataFrame({
    "term": ["Age", "Women", "Weight"],
    "estimate": [0.12, -1.84, 0.05],
    "se": [0.041, 0.612, 0.022],
    "p": [0.0041, 0.0029, 0.0243],
})
ts.table(columns="statistics").add_numbers(
    model,
    rows="term",
    stats={"Estimate (SE)": "{estimate:.2f} ({se:.3f})", "p-value": "{p:.3f}"},
)
```

### Beside rows that are calculated here

The column `arm` of the frame holds the treatments of the table:

```python
adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
exposure = pd.DataFrame({
    "label": "AUC (h*ug/mL), geometric mean",
    "arm": ["Low Dose", "High Dose"],
    "auc": [14.2, 28.4],
})
(
    safety.table()
    .add_summary("AGE", stats="mean (sd)")
    .add_numbers(exposure, rows="label", columns="arm", stats="{auc:.1f}")
)
```

The note below the table names the rows that were brought in.

### Errors

A name in `stats` that is no column of the frame:

```{.python .error}
ts.table().add_numbers(results, rows="quartile", columns="arm", stats="{mean:.1f}")
```

Two rows for one cell, because `columns` was left out:

```{.python .error}
print(ts.table().add_numbers(results, rows="quartile", stats="{estimate:.1f}"))
```

A treatment that the table does not have:

```{.python .error}
exposure["arm"] = ["Low", "High"]
safety.table().add_numbers(exposure, rows="label", columns="arm", stats="{auc:.1f}")
```
