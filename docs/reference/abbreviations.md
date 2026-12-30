{{signature}}

## See also

| | |
|---|---|
| [`Result.texts`](texts.md) | Replace any other text of the table |
| [Apply a house style](../guide/style.md) | User guide |

## Parameters

Without this method, a table explains only an abbreviation that stands in place of a value, such as
`NE`, not estimable.

`meanings`
:   Dictionary with each abbreviation and its meaning, for example `{"AE": "adverse event"}`.

    - Without a dictionary, as in `.abbreviations()`, the package explains its own statistics, such as
      `CI` and `SD`. Many journals ask for this. It knows ANCOVA, ANOVA, AUC, CI, CV, IQR, MMRM, Q1, Q3,
      ROC, SD and SE. `n`, `N` and `p` are not explained.
    - A dictionary explains only what it contains. For both, call the method twice.
      [Example](#explain-both).
    - `None` as the meaning leaves an abbreviation out, for example `{"SD": None}`.
    - `False` instead of a dictionary removes the footnote.

    An abbreviation that is not in the table raises an error, and case matters. With
    `ts.subject_data(...).abbreviations()` it does not: the dictionary applies to many tables, and each
    explains only those that it contains.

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
    labels={"BMIBL": "BMI", "AGE": "Age (years)"},
)
table = safety.summary(["AGE", "BMIBL"]).stats(["n", "mean (sd)"])
```

### Explain an abbreviation of your data

The last footnote lists the abbreviations in alphabetical order:

```python
table.abbreviations({"BMI": "body mass index"})
```

### Explain the statistics, for a journal

```python
table.abbreviations()
```

### Explain both

The two calls add up:

```python
table.abbreviations().abbreviations({"BMI": "body mass index"})
```

### Use your own words

```python
table.abbreviations({"n": "number of patients with a value", "SD": "std. deviation"})
```

### Remove the footnote

```python
table.abbreviations(False)
```

### Set the abbreviations of a whole study

Each table explains only the abbreviations that it contains:

```python
study = safety.abbreviations({"BMI": "body mass index", "AE": "adverse event"})
study.summary(["BMIBL"]).stats("mean (ci)")
```

### In a report

The abbreviations stay below your own footnotes. `position="first"` prints the source above all others:

```python
import tabreport as tr

(
    tr.Report(table.abbreviations({"BMI": "body mass index"}))
    .title("Table 1", "Age and body mass index")
    .footnote("Source: ADSL.", position="first")
    .footnote("BMI is the weight divided by the square of the height.")
)
```

### Errors

```{.python .error}
table.abbreviations({"BMII": "body mass index"})
```
