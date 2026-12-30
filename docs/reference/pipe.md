{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md), [`Result.precision`](precision.md) | Methods that are often combined in a function |
| [`subject_data`](subject_data.md#one-style-for-all-tables) | Define the subjects once, for many tables |
| [Apply a house style](../guide/style.md) | User guide |

## Parameters

`function`
:   Function that receives the table as its first argument. `.pipe()` returns what the function
    returns.

    - The name of your function, without parentheses, for example `.pipe(house_style)`.
    - A lambda, for example `.pipe(lambda table: table.stats("mean (sd)"))`.

    If it returns a table, you can continue with the next step. It may also return something else,
    such as a string or a report.

`args`
:   Positional arguments, passed after the table. For example, `.pipe(show, "n", "median")` is the
    same as `show(table, "n", "median")`.

`kwargs`
:   Keyword arguments. For example, `.pipe(decimals, mean=2)` is the same as
    `decimals(table, mean=2)`.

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
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"},
)
```

### `function`: a function with your own style

Write a function that takes a table and returns it with your style:

```python
def house_style(table):
    return table.stats("mean (sd)", categories="n/N (%)").precision(percent=".0%")

safety.summary(["AGE", "SEX"]).pipe(house_style)
```

`.pipe(house_style)` is the same as `house_style(table)`, but it keeps the order of the steps,
and you can add more methods after it:

```python
safety.summary(["AGE", "SEX"]).pipe(house_style).compare(
    "Placebo", groups=["High Dose"]
)
```

### `args`: pass arguments

Further arguments are passed on to the function:

```python
def show(table, *rows):
    return table.stats(list(rows))

safety.summary("AGE").pipe(show, "n", "median (q1, q3)", "min, max")
```

### `kwargs`: pass keyword arguments

```python
def decimals(table, mean=1, sd=2):
    return table.precision(mean=f".{mean}f", sd=f".{sd}f")

safety.summary("WEIGHTBL").stats("mean (sd)").pipe(decimals, mean=2, sd=3)
```

### Apply it to all tables of a study

On the result of `ts.subject_data`, the style applies to every table created from it:

```python
study = safety.pipe(house_style)
study.summary(["WEIGHTBL", "SEX"])
```

### A function that returns something else

The function can return anything, for example a sentence for your article:

```python
def sentence(table, group):
    return f"The mean age (SD) was {table.cell('Age (years)', group)} years."

safety.summary("AGE").stats("mean (sd)").pipe(sentence, "Placebo")
```

Or a report with a title, ready to save:

```python
import tabreport as tr

def report(table, *titles):
    return tr.Report(table).title(*titles)

safety.summary(["AGE", "SEX"]).pipe(report, "Table 14.1.1", "Demographic data")
```

### Errors

The function must return the table. Without `return`, the result is `None` and the next method
fails:

```{.python .error}
def forgotten(table):
    table.stats("mean (sd)")

safety.summary("AGE").pipe(forgotten).compare("Placebo")
```
