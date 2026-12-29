{{signature}}

## See also

| | |
|---|---|
| [`combine`](combine.md) | Put two tables into one |
| [`stat`](../guide/names.md) | Calculate one number, for a table of your own |
| [Finished numbers](../guide/combine.md#use-numbers-that-are-finished) | The guide to it |

## Parameters

`data`
:   Your finished numbers, as a table of pandas or Polars. It has one row for each cell of the table
    that you want, and one column for each number: `quartile`, `arm`, `months`, `low`, `high`. If
    two rows belong to the same cell, it stops and says which column tells them apart.

`rows`
:   The column with the names of the rows.

    - One name: `rows="PARAM"`.
    - Two or more names, `rows=["PARAM", "AVISIT"]`: the second stands under the first. If the
      second is empty in a row of your data, the numbers stand in the line of the first, as in
      "Stopped" and the reasons below it.

`columns`
:   The column with the groups. Each of its values becomes one column of the table.

    - One name: `columns="TRT01A"`.
    - Two names, `columns=["AVISIT", "TRT01A"]`: two headings, the first one above the second.

    If you leave it out, each text of `.stats()` becomes a column. Use this for the results of a
    model, with the ratio in one column and p in the next.

`within`
:   Repeats all rows for each value of this column, with the value as a heading: `within="PARAM"`. A
    list, `["SEX", "PARAM"]`, makes blocks inside blocks.

`levels`
:   The order and the names of values in `rows=`, `columns=` and `within=`. The name of the column
    stands first, then one of these:

    - A list gives the order: `{"arm": ["Placebo", "Low Dose"]}`.
    - A dictionary also gives new names. Your text stands first, the value in your data second:
      `{"arm": {"Low Dose": 1, "High Dose": 2}}`.

    A value that you do not name is left out, and a note counts its rows. Values cannot be joined
    here, because nothing is calculated. If you leave it out, the order is that of your data.

`labels`
:   Names for the columns with numbers, as the reader sees them: `labels={"sd": "SD"}`. The name in
    your data stands first. You see them if a text of `.stats()` has no name of its own, or if you
    do not use `.stats()`. In `"Mean: {mean:.1f}"` the name is already there.

`group_n`
:   How many people each group has. It prints as `N = 86` in the heading. The name of the group
    stands first, then the number: `group_n={"Placebo": 86, "High Dose": 72}`. You can use the value
    in your data or the new name from `levels=`.

    It needs `columns=`. With two columns the names are those of the first one. A group that you
    leave out has no N. The number is only printed, and no percent is calculated from it.

## Examples

The numbers can come from SAS, from R or from a paper. Here pandas makes them from the vital signs
of a public CDISC study: one row for each measurement, visit and treatment.

```python
import pandas as pd
import tabular_summary as ts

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

### `rows=` and `columns=`: where each number stands

`.stats()` says what stands in a cell. The words in braces are the names of your columns, and `:.1f`
asks for one digit after the point.

```python
late = numbers[numbers["AVISIT"] == "Week 24"]
table = ts.from_numbers(late, rows="PARAM", columns="TRT01A")
table.stats("{mean:.1f} ({sd:.1f})")
```

### `rows=`: two columns

The second one stands under the first:

```python
ts.from_numbers(numbers, rows=["PARAM", "AVISIT"], columns="TRT01A").stats(
    "{mean:.1f} ({sd:.1f})"
)
```

If the second one is empty, the numbers stand in the row of the first. That is the usual table of
who left a study:

```python
left = pd.DataFrame({
    "status": ["Completed", "Stopped", "Stopped", "Stopped"] * 2,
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

The first one stands above the second:

```python
ts.from_numbers(numbers, rows="PARAM", columns=["AVISIT", "TRT01A"]).stats("{mean:.1f}")
```

Without `columns=` every text of `.stats()` is a column. This fits the results of a model. A column
with the name `p` prints `<0.001` and never `0.000`.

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

### `within=`: the table once for each value

Here once for each measurement, and in it one part for each visit:

```python
ts.from_numbers(numbers, rows="AVISIT", columns="TRT01A", within="PARAM").stats(
    ["n: {n}", "Mean (SD): {mean:.1f} ({sd:.1f})"]
)
```

### `levels=`: order and names

A list gives only the order, and a dictionary also new names. The new name stands first, the value of
your data second:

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

It stands in the heading of the group:

```python
ts.from_numbers(
    late,
    rows="PARAM",
    columns="TRT01A",
    group_n={"Placebo": 86, "Low Dose": 96, "High Dose": 72},
).stats("{mean:.1f} ({sd:.1f})")
```

### `labels=`: names for your columns

Without `.stats()` the table shows every column that is left. `labels=` gives them better names:

```python
ts.from_numbers(
    late.drop(columns="AVISIT"),
    rows="PARAM",
    columns="TRT01A",
    labels={"n": "Patients", "mean": "Mean", "sd": "SD"},
)
```

### `.stats()`: several rows in each cell

A list gives several rows. The text before the colon is the name of the row:

```python
table.stats(["Patients: {n}", "Mean: {mean:.1f}", "SD: {sd:.2f}"])
```

### `.stats()`: other cells for one row

A dictionary changes single rows. First the column with the names of the rows, then the row. This is
usual for drug concentrations, with a mean for one row and a median for the next:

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

### `.stats(no_value=)`: an empty number

An empty number prints `NE`, "not estimable". In survival tables this is usual for the third
quartile, the time until 75% of the patients have died:

```python
months = pd.DataFrame({
    "quartile": ["First quartile", "Median", "Third quartile"] * 2,
    "arm": ["Chemotherapy"] * 3 + ["New drug"] * 3,
    "months": [10.7, 18.5, None, 19.8, 29.7, None],
})
survival = ts.from_numbers(months, rows="quartile", columns="arm")
survival.stats("{months:.1f}")
```

`no_value=` takes another text, or `""` for a blank cell:

```python
survival.stats("{months:.1f}", no_value="not reached")
```

### `.stats(zero=)`: nobody

A count of 0 prints `0`, without the percent. `zero=` changes the text:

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

### `.precision()`: how exact

It is for columns that have no `:.1f` in `.stats()`. One text for all columns, or one for each:

```python
table.stats("{mean} ({sd})").precision(".2f")
```

```python
table.stats("{mean} ({sd})").precision(mean=".0f", sd=".1f")
```

### Numbers of `ts.stat`

`ts.stat` has a function for one number at a time. This is a rate of injuries for 1,000 hours of
sport, with its interval:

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

### When something is wrong

A cell takes one row of your data. If there are two, the message says which column tells them apart:

```{.python .error}
ts.from_numbers(numbers, rows="PARAM", columns="TRT01A").stats("{mean:.1f}")
```

A name that is not in your data stops:

```{.python .error}
table.stats("{means:.1f}")
```

Nothing is calculated here, so there is no comparison:

```{.python .error}
table.compare("Placebo")
```
