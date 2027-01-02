# Errors and warnings

A message states what is wrong and what to write instead. If a name does not exist, it suggests the closest one.

| | |
|---|---|
| `ts.InputError` | An argument is not valid, or it does not fit your data. It is also a `ValueError`. The steps for the [look](table/look.md) and for the files raise it too, for example for a folder that does not exist |
| `ts.SummaryError` | Base class of all errors. It also catches a file that cannot be written, because another program has it open |
| `ts.SummaryWarning` | The result was created, but it needs your attention |
| `tr.ReportError` | The same class as `ts.SummaryError`, for programs that only use the package `tabreport` |
| `tr.ReportWarning` | A warning about the look or a file |

Some mistakes raise an error of Python instead:

| Mistake | Error |
|---|---|
| A misspelled function, for example `ts.tabel(...)` | `AttributeError` |
| A misspelled parameter of a function, for example `ts.subject_data(..., group="SEX")` | `TypeError` |
| A column that `.numbers` does not have | `KeyError` |

## See also

| | |
|---|---|
| [`table`](table.md) | Start a table |
| [`Table.explain`](table/explain.md) | Who is counted in a cell |

## Examples

`adsl` contains the subjects of a public CDISC study.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
people = ts.table(adsl, id="USUBJID", columns="TRT01A")
```

### Read the message

This variable does not exist. The message suggests the closest name:

```{.python .error}
people.add_summary("AGEE")
```

A word that a step does not know:

```{.python .error}
people.add_summary("AGE", stat="mean")
```

### Catch an error

In a program that creates many tables, you can print the message and continue:

```python
for column in ["AGE", "AGEE"]:
    try:
        table = people.add_summary(column)
        print(column, "created")
    except ts.InputError as error:
        print(column, "skipped:", error)
```

`ts.InputError` does not include the errors of Python. To continue after any error, write
`except Exception as error:`.

### Turn warnings into errors

By default, a warning is printed and the program continues. A program that runs without supervision should stop:

```{.python .skip}
import warnings

import tabreport as tr

warnings.simplefilter("error", ts.SummaryWarning)
warnings.simplefilter("error", tr.ReportWarning)
```
