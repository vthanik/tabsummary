{{signature}}

## See also

| | |
|---|---|
| [`combine`](combine.md) | Combine several tables into one |
| [`stat`](../guide/names.md) | Statistical functions that return numbers |
| [Create a table from existing results](../guide/combine.md#create-a-table-from-existing-results) | User guide |

## Parameters

`data`
:   Data frame with your results: one row for each cell of the table, and one column for each
    number, such as `mean` and `sd`. Two rows for the same cell raise an error that names the column
    which tells them apart.

`rows`
:   Column with the row labels.

    - One column, for example `rows="PARAM"`.
    - A list of two columns, for example `rows=["PARAM", "AVISIT"]`. The second column is nested in
      the first. If the second is empty, the numbers are shown in the row of the first, for example in
      a row `Discontinued` with the reasons below it.
    - A dictionary with a label, for example `rows={"event": "Adverse event"}`. The label is the heading of
      the first column. `within` takes one in the same way.

`columns`
:   Column with the groups. Each of its values becomes a column of the table.

    - One column, for example `columns="TRT01A"`.
    - A list of two columns, for example `columns=["AVISIT", "TRT01A"]`. The headings of the first
      stand above those of the second.

    If you leave it out, each cell of `.stats()` becomes a column, for example the hazard ratio and
    the p-value of a model.

`within`
:   Column that splits the table into blocks, one below the other, for example `within="PARAM"`. A
    list, for example `["SEX", "PARAM"]`, nests the blocks.

`levels`
:   Order and names of the values in `rows`, `columns` and `within`. Default: the order of the data.

    - A list sets the order, for example `{"arm": ["Placebo", "Low Dose"]}`.
    - A dictionary also renames, for example `{"arm": {"Low Dose": 1, "High Dose": 2}}`. The new name
      comes first, then the value in the data.

    Rows with a value that you do not list are left out, and a note counts them. Values cannot be
    combined, because nothing is calculated.

`labels`
:   Labels for the columns with numbers, for example `labels={"sd": "SD"}`. They are used where a cell
    of `.stats()` has no label of its own.

`group_n`
:   Number of subjects in each group, shown in the heading, such as `N = 86`. For example,
    `group_n={"Placebo": 86, "High Dose": 72}` sets the number of two groups. The key is the value in
    the data or the new name from `levels`. Requires `columns`; with two columns, it refers to the
    first. The number is only printed, not used in a calculation.

## Examples

The numbers can come from SAS, R or a publication. In this example, pandas calculates them from
the vital signs of a public CDISC study, with one row for each measurement, visit and treatment.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv")
shown = advs["PARAMCD"].isin(["PULSE", "SYSBP"]) & advs["AVISIT"].isin(
    ["Baseline", "Week 24"]
)
values = advs[shown].merge(adsl[adsl["SAFFL"] == "Y"])
values = values.sort_values(["PARAMCD", "AVISITN", "TRT01AN"])
numbers = values.groupby(["PARAM", "AVISIT", "TRT01A"], sort=False, as_index=False)[
    "AVAL"
].agg(n="count", mean="mean", sd="std")
numbers.head(4)
```

### `rows=` and `columns=`: the position of each number

`.stats()` defines the content of the cells. The names in braces are columns of your data, and
`:.1f` means one decimal.

```python
late = numbers[numbers["AVISIT"] == "Week 24"]
table = ts.from_numbers(late, rows="PARAM", columns="TRT01A")
table.stats("{mean:.1f} ({sd:.1f})")
```

### `rows=`: two columns

The second column is nested in the first:

```python
ts.from_numbers(numbers, rows=["PARAM", "AVISIT"], columns="TRT01A").stats(
    "{mean:.1f} ({sd:.1f})"
)
```

If the second column is empty, the numbers are shown in the row of the first. This is the usual
layout of a disposition table:

```python
left = pd.DataFrame({
    "status": ["Completed", "Discontinued", "Discontinued", "Discontinued"] * 2,
    "reason": ["", "", "Adverse event", "Other"] * 2,
    "arm": ["Placebo"] * 4 + ["High Dose"] * 4,
    "n": [58, 28, 8, 20, 27, 45, 35, 10],
    "percent": [67.4, 32.6, 9.3, 23.3, 37.5, 62.5, 48.6, 13.9],
})
people = {"Placebo": 86, "High Dose": 72}
ts.from_numbers(
    left, rows=["status", "reason"], columns="arm", group_n=people
).stats("{n} ({percent:.1f})")
```

### `columns=`: two columns, or none

The headings of the first column are placed above those of the second:

```python
ts.from_numbers(numbers, rows="PARAM", columns=["AVISIT", "TRT01A"]).stats("{mean:.1f}")
```

Without `columns`, each string of `.stats()` becomes a column. This is useful for the results of
a model. A column named `p` is shown as `<0.001`, never as `0.000`.

```python
effects = pd.DataFrame({
    "predictor": ["Age, for 10 years", "Women", "ECOG score"],
    "ratio": [1.117, 0.575, 1.590],
    "low": [0.931, 0.414, 1.273],
    "high": [1.340, 0.799, 1.986],
    "p": [0.2324, 0.00098, 0.00004],
})
ts.from_numbers(effects, rows="predictor").stats(
    ["Hazard ratio (95% CI): {ratio:.2f} ({low:.2f}, {high:.2f})", "{p}"]
)
```

### `within=`: one block for each value

One block for each measurement, with the visits nested in it:

```python
ts.from_numbers(numbers, rows="AVISIT", columns="TRT01A", within="PARAM").stats(
    ["n: {n}", "Mean (SD): {mean:.1f} ({sd:.1f})"]
)
```

### `levels=`: order and names

A list sets the order. A dictionary also renames the values: the new name comes first, then the
value in the data:

```python
ts.from_numbers(
    late,
    rows="PARAM",
    columns="TRT01A",
    levels={
        "TRT01A": {"Placebo": "Placebo", "54 mg": "Low Dose", "81 mg": "High Dose"},
        "PARAM": {
            "Systolic pressure": "Systolic Blood Pressure (mmHg)",
            "Pulse": "Pulse Rate (beats/min)",
        },
    },
).stats("{mean:.1f}")
```

### `group_n=`: the N of each group

The number is shown in the heading of the group:

```python
ts.from_numbers(
    late,
    rows="PARAM",
    columns="TRT01A",
    group_n={"Placebo": 86, "Low Dose": 96, "High Dose": 72},
).stats("{mean:.1f} ({sd:.1f})")
```

### `labels=`: label the columns

Without `.stats()`, the table shows all remaining columns. `labels` gives them better headings:

```python
ts.from_numbers(
    late.drop(columns="AVISIT"),
    rows="PARAM",
    columns="TRT01A",
    labels={"n": "Patients", "mean": "Mean", "sd": "SD"},
)
```

### `.stats()`: several rows in each cell

Each name in braces is a column of your data. After a colon you can set its format:

| In the text | Meaning | 12.345 |
|---|---|---|
| `{mean}` | The decimals follow your data, or the format of [`.precision()`](precision.md#precision-formats) | 12.3 |
| `{mean:.1f}` | One decimal | 12.3 |
| `{mean:.3g}` | Three significant figures | 12.3 |
| `{percent:.1%}` | One decimal and a percent sign | 12.3% |

- `{percent:.1%}` does not multiply by 100, unlike Python. Give a percent as a number from 0 to 100.
- A column named `p`, `pval` or `p_value` is shown as a p-value with three decimals, such as `0.041` or
  `<0.001`, unless you set a format.
- A cell without a row in the data stays blank.
- Without `.stats()`, the table shows all other columns, also those with text.

A list gives several rows. The text before the colon is the row label:

```python
table.stats(["Patients: {n}", "Mean: {mean:.1f}", "SD: {sd:.2f}"])
```

### `.stats()`: different cells for one row

A dictionary changes single rows: first the column with the row labels, then the row. This is
common for pharmacokinetic parameters, with means for some and medians for others:

```python
drug = pd.read_csv("data/adpp.csv").merge(adsl).sort_values("TRT01AN")
drug = drug[drug["PARAMCD"].isin(["CMAX", "LAMZHL"])]
drug = drug.groupby(["PARAM", "TRT01A"], sort=False, as_index=False)["AVAL"].agg(
    ["mean", "std", "median", "min", "max"]
)
ts.from_numbers(drug, rows="PARAM", columns="TRT01A").stats({
    "PARAM": {
        "Cmax (ug/mL)": "Mean (SD): {mean:.2f} ({std:.2f})",
        "Half-life (h)": "Median (min, max): {median:.2f} ({min:.2f}, {max:.2f})",
    }
})
```

### `.stats(no_value=)`: the text for an empty cell

An empty number is shown as `NE`, "not estimable". This is common for the third quartile in
survival tables, if fewer than 75% of the subjects had the event:

```python
months = pd.DataFrame({
    "quartile": ["First quartile", "Median", "Third quartile"] * 2,
    "arm": ["Chemotherapy"] * 3 + ["New drug"] * 3,
    "months": [10.7, 18.5, None, 19.8, 29.7, None],
})
survival = ts.from_numbers(months, rows="quartile", columns="arm")
survival.stats("{months:.1f}")
```

`no_value` sets another text. `""` leaves the cell empty:

```python
survival.stats("{months:.1f}", no_value="not reached")
```

### `.stats(zero=)`: the text for a count of 0

A count of 0 is shown as `0`, without the percent. The percent is recognized by a `%` after it, or by its
column name, which contains `percent`, `perc` or `pct`. With another name, such as `share`, the cell is
`0 (0.0)`. `zero` changes the text:

```python
fainted = pd.DataFrame({
    "event": ["Fainting", "Fainting"],
    "arm": ["Placebo", "High Dose"],
    "n": [0, 2],
    "percent": [0, 2.8],
})
faint = ts.from_numbers(fainted, rows="event", columns="arm")
faint.stats("{n} ({percent:.1f})")
```

```python
faint.stats("{n} ({percent:.1f})", zero="0 (0.0)")
```

### Fractions as percentages

If your data hold fractions from 0 to 1, multiply them by 100 first:

```python
share = pd.DataFrame({
    "event": ["Fall", "Fracture", "Fall", "Fracture"],
    "arm": ["Placebo", "Placebo", "High Dose", "High Dose"],
    "n": [6, 0, 9, 2],
    "fraction": [0.0698, 0, 0.125, 0.0278],
})
share["percent"] = 100 * share["fraction"]
ts.from_numbers(share, rows="event", columns="arm").stats("{n} ({percent:.1%})")
```

### `.precision()`: set the decimals

It applies to columns without a format in `.stats()`. Set one format for all columns, or one for
each:

```python
table.stats("{mean} ({sd})").precision(".2f")
```

```python
table.stats("{mean} ({sd})").precision(mean=".0f", sd=".1f")
```

### Numbers of `ts.stat`

The functions of `ts.stat` return a single result each. This example calculates injury rates per
1,000 hours with their intervals:

```python
players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv").merge(players)

rows = []
for sport, some in players.groupby("sport"):
    count = int((injuries["sport"] == sport).sum())
    rate = ts.stat.rate(count, some["hours"].sum(), per=1000)
    rows.append((sport, count, rate.estimate, rate.conf_low, rate.conf_high))
rates = pd.DataFrame(rows, columns=["sport", "count", "rate", "low", "high"])

ts.from_numbers(rates, rows="sport").stats(
    ["Injuries: {count}", "Rate (95% CI): {rate:.2f} ({low:.2f}, {high:.2f})"]
)
```

### Errors

Each cell takes one row of your data. If there are two, the message names the column in which
they differ:

```{.python .error}
ts.from_numbers(numbers, rows="PARAM", columns="TRT01A").stats("{mean:.1f}")
```

A column that does not exist:

```{.python .error}
table.stats("{means:.1f}")
```

`.compare()` and `.p_values()` are not possible, because the data behind the numbers are missing.
