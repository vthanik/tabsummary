{{signature}}


## See also

| | |
|---|---|
| [`Table.add_summary`](add_summary.md) | The word `"missing"` in `stats` counts the empty values in each treatment |
| [`Table.add_count`](add_count.md) | The row "Missing" counts them in each treatment |
| [Table 1](../../guide/table-1.md) | User guide |

## Parameters

`label`
:   The label of the column, for example `add_missing("Is null")`. Default: `"Missing"`.

## What is counted

- **Percentages stay as they are.** 100% is still N, with the subjects who have no value. The row "Missing" below the
  values of a counted variable is left out, because its number stands in the variable now, so the percentages of the
  rows can add up to less than 100. For percentages of the subjects with a value write `denominator="with_value"` in
  the [table](../table.md#denominator-and-denominator_by-what-100-is). An empty value that you name yourself in `levels` keeps its row.
- **Each page, row group and subgroup has its own number**, for the subjects that stand there. So has each block of
  [`ts.concat`](../concat.md).
- `where` in the step of a row chooses whose values are looked at.
- A row with a text and a condition, `add_count(rows={"Women": {"SEX": "F"}})`, has the empty values of the variable
  in its condition. A row of all subjects has no number.
- In a table of records, such as adverse events, only the subjects with a record are looked at, as in the row itself.
  A variable of the records stops with an error: a subject without an event has no empty value there.

## Examples

```python
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
table = (
    ts.table(lung, id="patient", columns="sex", total=True)
    .add_summary("age", "weight_loss", stats="mean (sd)")
    .add_count("ecog")
)
table.add_missing()
```

### `label=`: another label

Here, 100 % is also the subjects with a value, so the percentages of the rows add up to 100:

```python
(
    ts.table(lung, id="patient", columns="sex", denominator="with_value")
    .add_count("ecog", stats="n (%)")
    .add_missing(label="Number missing")
)
```

### Errors

An adverse event is not a variable of the subjects:

```{.python .error}
adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
print(safety.table(adae).add_count("AESEV").add_missing())
```
