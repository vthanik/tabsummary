{{signature}}


## See also

| | |
|---|---|
| [`denominator=`](../table.md#denominator-and-denominator_by-what-100-is) | What 100% is |
| [`Table.explain`](explain.md) | Who is counted in a cell |
| [Shift tables](../../guide/shift.md) | User guide |

## Parameters

`label`
:   The label of the column, for example `"Patients"`. Default: `"N"`.

## What the number is

- **The number that is 100%** for the percentages beside it. 2 of 54 is 3.7%, and the column shows the 54. The
  package takes it from `denominator`, which needs a variable such as `denominator_by="BNRIND"`. You cannot write a number
  yourself.
- **A subject with an empty value counts.** If the value at week 24 is missing, the subject is in N and stands in a
  column "Missing". A subject without a record at week 24 is not in N. To leave out the empty values, write
  `"ANRIND": "not missing"` in `where`.
- **Each treatment has its own column** if the table has several.
- If 100% is the N below the treatment, every row has the same number, which is printed there already. The step
  then stops with an error.

## Examples

Here, 100% is the subjects with the same category at baseline:

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
table = safety.table(
    adlb,
    where={"PARAMCD": "ALT", "AVISIT": "Week 24"},
    columns="ANRIND",
    pages="TRT01A",
    denominator_by="BNRIND",
    levels={"ANRIND": order, "BNRIND": order},
    labels={"ANRIND": "At week 24", "BNRIND": "Baseline"},
).add_count("BNRIND")
table.add_denominator()
```

### `label=`: another label

```python
table.add_denominator(label="Patients")
```

### Errors

The number below each treatment is 100% already:

```{.python .error}
print(safety.table().add_count("SEX").add_denominator())
```
