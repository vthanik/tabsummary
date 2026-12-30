{{signature}}

## See also

| | |
|---|---|
| [`Result.texts`](texts.md) | Replace any other text of the table |
| [`Result.headings`](headings.md) | Set where the labels of groups are placed |

## Parameters

`show`
:   Whether the headings show the number of subjects, and with which text. The numbers come from
    the data. You do not write them.

    - `True`: prints `N = 86` below the name of each group. This is how every table starts. Use it to
      undo an earlier `.show_n(False)`.
    - `False`: prints no numbers.
    - A string: the text to print, with `{n}` in place of the number, for example `"(N={n})"`.

    To write the number beside the name of a group, use [`.texts()`](texts.md#show-n-above-subgroups).
    In a table of [`ts.combine`](combine.md#tables-with-different-subjects) that has N in rows, a string
    raises an error, and `False` removes the rows.

## Examples

The data come from a public CDISC study, with one row for each subject.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
    labels={"AGE": "Age (years)", "SEX": "Sex"},
)
```

### Another text

```python
safety.summary(["AGE", "SEX"]).show_n("(N={n})")
```

### Without the numbers

```python
safety.summary(["AGE", "SEX"]).show_n(False)
```

### All tables of a study except one

```python
study = safety.show_n(False)
study.summary("SEX")
```

```python
study.summary("SEX").show_n()
```

### Errors

The text needs `{n}`:

```{.python .error}
safety.summary("SEX").show_n("N")
```
