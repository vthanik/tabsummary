{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md) | Other statistics, and your own name for a row |
| [`texts=` in a figure](plot/index.md#words-of-all-figures) | The same for every text of a figure |
| [Order and names](../guide/order.md) | Other names for the groups, everywhere at once |

## Parameters

`texts`
:   A dictionary. On the left the text that you see in the table, on the right the text that you
    want.

    - **A whole text**, such as the row `"n"`, changes only where it stands alone. The `n` in
      `Sex, n (%)` stays.
    - **A part of longer texts**, such as `"Odds ratio"`, changes in all of them, also in the
      headings and the notes. The numbers in the cells never change.
    - **The number of subjects** in the headings is `"N = {n}"`: `{"N = {n}": "(N={n})"}`.
    - **Nothing**, `""`, takes a note away.
    - A line break is `\n`.

    A text that is not in the table stops, and the message names the nearest one. Only after
    `ts.subject_data` this is different: there the same dictionary serves many tables, and not
    each of them has every text.

## Examples

The data are from a public CDISC study: one row for each patient.

```python
import pandas as pd
import tabular_summary as ts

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

### Rows and headings

```python
safety.summary(["AGE", "SEX"]).texts(
    {
        "Mean (SD)": "Average (SD)",
        "F": "Female",
        "M": "Male",
        "N = {n}": "(N={n})",
    }
)
```

### A word in a cell

The table of a model writes `reference` beside the group that the others are compared with:

```python
model = safety.model(
    kind="logistic",
    event={"EOSSTT": "DISCONTINUED"},
    predictors=["AGE", "TRT01A"],
    reference={"TRT01A": "Placebo"},
)
model.texts({"reference": "Ref.", "Odds ratio": "OR"})
```

### Another note, or none

Copy the note from the table, as a whole. `.notes` lists them:

```python
table = safety.summary("AGE").stats("mean (ci)")
for note in table.notes:
    print(note)
```

```python
table.texts({"95% CI of a mean: t interval.": "CI: confidence interval."})
```

```python
table.texts({"95% CI of a mean: t interval.": ""})
```

### All tables of a study

```python
study = safety.texts({"Mean (SD)": "Average (SD)", "Median": "Middle value"})
study.summary("AGE")
```

!!! tip "Write it as the last step"
    `.texts()` looks for the texts that the table prints at the end. A step behind it can change
    them again.

### When something is wrong

```{.python .error}
model.texts({"refrence": "Ref."})
```
