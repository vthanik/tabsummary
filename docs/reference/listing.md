{{signature}}

## See also

| | |
|---|---|
| [`over_time`](over_time.md) | Only the statistics at each visit, with comparisons of the groups |
| [`lines`](plot/lines.md) | A figure with one line for each subject |
| [Listing of adverse events](../examples/listing.md) | Whole records, one below the other, with `tr.Report` |

## Parameters

`data`
:   Data frame with one row for each value: the subject, the time and the value. Two rows for the same cell
    raise an error that names the column which tells them apart.

`value`
:   Column with the values, for example `"AVAL"`. It can also hold text, such as `Y` and `N`. Statistics need
    numbers.

`rows`
:   Column with the row labels, usually the subject.

    - The name of a column, for example `rows="USUBJID"`.
    - A dictionary with a label for the heading, for example `rows={"USUBJID": "Subject"}`.

`columns`
:   Column whose values become the columns, usually the time.

    - One column, for example `columns="HOUR"`. Its label stands above the times.
    - A dictionary with a label, for example `columns={"HOUR": "Hours after the dose"}`.
    - A list of two columns, for example `columns=["PERIOD", "HOUR"]`. The values of the first stand
      above those of the second.

`within`
:   Column that splits the table into blocks, one below the other, for example `within="TRT01A"`. Each
    block has its own statistics. A list, for example `["PARAM", "TRT01A"]`, nests the blocks, and a
    dictionary gives labels.

`text`
:   Column with the text of a value, such as `BLQ`, for example `text="AVALC"`. The text is shown in
    place of the number, and where it is empty, the number is shown. The statistics use the number,
    and a note says which one.

`marks`
:   Values to mark with a raised letter. The reason comes first, then the condition, written as in
    `where`, for example `marks={"Sample taken late": {"LATE": "Y"}}`. A note below the table explains
    each letter. Marked values count in the statistics.

    The letters follow the order of the reasons, first those of `marks`, then those of `exclude`, up to 26. A
    value with two reasons has both letters. A condition that fits no value gives a warning.

`exclude`
:   Values to mark and to leave out of the statistics, written as `marks`. They stay visible.
    [Example](#exclude-and-marks-letters-with-a-reason).

`where`
:   Condition for the rows of `data`, for example `where={"PARAMCD": "DRUGX"}`. All other rows are
    left out. [All conditions](../guide/order.md#select-rows-with-where).

`levels`
:   Order and names of the values in `rows`, `columns` and `within`. Default: in ascending order.

    - A list sets the order, for example `{"TRT01A": ["Low Dose", "High Dose"]}`.
    - A dictionary also renames, for example `{"TRT01A": {"54 mg": "Low Dose"}}`. The new name comes
      first, then the value in the data.

    Rows with a value that you do not list are left out, and a note counts them. Values cannot be combined,
    because a cell takes one value.

`labels`
:   Labels of columns, for example `labels={"HOUR": "Hours after the dose"}`. An empty label, for
    example `{"HOUR": ""}`, removes the heading above the times.

`confidence`
:   Confidence level of the intervals in `.stats()`, between 0 and 1. Default: `0.95`.

## Examples

The data are drug concentrations, one row for each subject and time. To keep the tables short, the examples
show five subjects for each dose.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adpc = pd.read_csv("data/adpc.csv").merge(adsl[["USUBJID", "TRT01A"]])
adpc = adpc[adpc["HOUR"].isin([0, 1, 2, 4, 8, 16])]
subjects = adpc.drop_duplicates("USUBJID").sort_values("USUBJID")
high = subjects[subjects["TRT01A"] == "High Dose"]["USUBJID"].head(5)
both = subjects.groupby("TRT01A").head(5)["USUBJID"]
levels = adpc[adpc["USUBJID"].isin(high)]
levels.head(3)
```

### One row for each subject

```python
ts.listing(levels, "AVAL", rows="USUBJID", columns="HOUR")
```

Labels make better headings:

```python
subject, hour = {"USUBJID": "Subject"}, {"HOUR": "Hours after the dose"}
table = ts.listing(levels, "AVAL", rows=subject, columns=hour)
table
```

### `.stats()`: statistics below the values

```python
table.stats(["n", "mean (sd)", "median", "min, max"])
```

### `.stats(place="beside")`: statistics of each row

```python
table.stats(["mean", "max"], place="beside")
```

Two steps give statistics at both places:

```python
table.stats(["n", "mean"]).stats("max", place="beside")
```

### `.precision()`: set the decimals

One format applies to the values and to the statistics:

```python
table.stats(["n", "mean", "sd"]).precision(".3g")
```

### `within=`: one block for each group

```python
ts.listing(
    adpc[adpc["USUBJID"].isin(both)],
    "AVAL",
    rows=subject,
    columns=hour,
    within={"TRT01A": "Treatment"},
    levels={"TRT01A": ["Low Dose", "High Dose"]},
).stats(["n", "mean (sd)"])
```

### `text=`: a text in place of a number

The column `AVALC` holds `<BLQ` for values below the limit of quantification. The number in `AVAL` is 0
there, so the note says that they count as 0:

```python
ts.listing(levels, "AVAL", rows=subject, columns=hour, text="AVALC").stats("mean")
```

If the number is missing instead, the value is not in the statistics, and the note says so:

```python
blq = levels.assign(AVAL=levels["AVAL"].where(levels["AVAL"] > 0))
ts.listing(blq, "AVAL", rows=subject, columns=hour, text="AVALC").stats(["n", "mean"])
```

### `exclude=` and `marks=`: letters with a reason

An excluded value stays visible, but the statistics leave it out. A marked value counts:

```python
ts.listing(
    levels,
    "AVAL",
    rows=subject,
    columns=hour,
    marks={"Sample taken 25 minutes late": {"USUBJID": high.iloc[0], "HOUR": 4}},
    exclude={"Vomited after the dose": {"USUBJID": high.iloc[1], "HOUR": ">=2"}},
).stats(["n", "mean"])
```

A value with two reasons has two letters. The statistics leave it out, because one of the reasons is in
`exclude`:

```python
ts.listing(
    levels,
    "AVAL",
    rows=subject,
    columns=hour,
    marks={"Above 2.7 ug/mL": {"AVAL": ">2.7"}},
    exclude={"Tube broken": {"USUBJID": high.iloc[2], "HOUR": [4, 8]}},
).stats(["n", "max"])
```

### `columns=`: two columns

The values of the first column stand above those of the second:

```python
days = pd.concat([levels.assign(DAY="Day 1"), levels.assign(DAY="Day 8")])
days = days[days["HOUR"].isin([1, 2, 4])]
ts.listing(days, "AVAL", rows=subject, columns=["DAY", "HOUR"], labels={"HOUR": "Hour"})
```

### `where=`: only some rows

A string with `>=` or `<` is a limit. `where` takes several conditions, and all of them must be true:

```python
ts.listing(
    adpc,
    "AVAL",
    rows=subject,
    columns=hour,
    where={"USUBJID": [*both], "TRT01A": "Low Dose", "HOUR": "<=4"},
)
```

### `confidence=`: another confidence level

```python
ts.listing(levels, "AVAL", rows=subject, columns=hour, confidence=0.90).stats(
    ["n", "mean", "mean ci"]
)
```

### Text values

A column with text gives a grid of texts, for example who attended each visit:

```python
visits = pd.DataFrame({
    "patient": ["01", "01", "02", "02", "03"],
    "visit": ["Week 2", "Week 4", "Week 2", "Week 4", "Week 2"],
    "attended": ["Yes", "Yes", "Yes", "No", "Yes"],
})
ts.listing(visits, "attended", rows="patient", columns="visit", labels={"visit": ""})
```

### `.numbers`: the values behind the table

`.numbers` has one row for each value and each statistic, not rounded:

```python
table.stats("mean").numbers.tail(3)[["group", "statistic", "value", "text"]]
```

### Errors

Each cell takes one value. If there are two, the message names the column in which they differ:

```{.python .error}
ts.listing(days, "AVAL", rows="USUBJID", columns="HOUR")
```

A listing does not compare groups:

```{.python .error}
table.compare()
```
