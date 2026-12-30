# Errors and warnings

A message states what is wrong and what to write instead. If a name does not exist, it suggests the
closest one.

| | |
|---|---|
| `ts.InputError` | An argument is not valid, or it does not fit your data. It is also a `ValueError` |
| `ts.SummaryError` | Base class of the errors of the package |
| `ts.SummaryWarning` | The result was created, but it needs your attention |

Some mistakes raise an error of Python instead:

| Mistake | Error |
|---|---|
| A name that is not in `.tables` | `KeyError` |
| A method that does not exist, for example `.stat()` | `AttributeError` |
| A misspelled parameter of a method, for example `.headings(name=...)` | `TypeError` |

## See also

| | |
|---|---|
| [`summary`](summary.md) | Descriptive statistics of the subjects |
| [Notes of a result](results.md#tablenotes-the-notes) | What was left out, and which methods were used |

## Examples

`adsl` contains the subjects of a public CDISC study.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
```

### Read the message

This column does not exist. The message suggests the closest name:

```{.python .error}
ts.summary(adsl, "AGEE", by="TRT01A")
```

### Catch an error

In a program that creates many tables, you can print the message and continue:

```python
for column in ["AGE", "AGEE"]:
    try:
        table = ts.summary(adsl, column, by="TRT01A")
        print(column, "created")
    except ts.InputError as error:
        print(column, "skipped:", error)
```

`ts.InputError` does not include the errors of Python. To continue after any error, write
`except Exception as error:`.

### Turn warnings into errors

By default, a warning is printed and the program continues. A program that runs without supervision
should stop:

```{.python .skip}
import warnings

warnings.simplefilter("error", ts.SummaryWarning)
```
