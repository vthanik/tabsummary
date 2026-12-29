{{signature}}

## See also

| | |
|---|---|
| [`Result.stats`](stats.md), [`Result.precision`](precision.md) | The steps that you may want to put together |
| [`subject_data`](subject_data.md#one-style-for-all-tables) | One style for all tables of a study |
| [The look of a table](../guide/style.md) | Fonts, lines and colors |

## Parameters

`function`
:   Your own function. The table goes in as its first value, and `.pipe()` gives back what the
    function gives back.

    - The name of a function, without brackets: `.pipe(house_style)` and not `.pipe(house_style())`.
    - A short function in place: `.pipe(lambda table: table.stats("mean (sd)"))`.

    If the function gives back a table, you can go on with the next step. So do not forget
    `return`. It can also give back something else, such as a text or a report, and then the chain
    ends there.

`args`
:   More values for your function, in their order. They go in behind the table:
    `.pipe(show, "n", "median")` is the same as `show(table, "n", "median")`. If you write nothing,
    the function gets only the table.

`kwargs`
:   More values for your function, with their names: `.pipe(decimals, mean=2)` is the same as
    `decimals(table, mean=2)`. The names are those that you gave in `def`. A name that your
    function does not know stops with the usual message of Python.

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
    labels={"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)", "SEX": "Sex"},
)
```

### `function`: your own style, in one word

A function takes a table and gives one back. Write the steps of your style in it once:

```python
def house_style(table):
    return table.stats("mean (sd)", categories="n/N (%)").precision(percent=".0%")


safety.summary(["AGE", "SEX"]).pipe(house_style)
```

`.pipe(house_style)` is the same as `house_style(table)`. But the steps stay in the order in which
they happen, and you can go on after it:

```python
safety.summary(["AGE", "SEX"]).pipe(house_style).compare(
    "Placebo", groups=["High Dose"]
)
```

### `args`: more for your function

What you write after the function goes to it too:

```python
def show(table, *rows):
    return table.stats(list(rows))


safety.summary("AGE").pipe(show, "n", "median (q1, q3)", "min, max")
```

### `kwargs`: more, with names

```python
def decimals(table, mean=1, sd=2):
    return table.precision(mean=f".{mean}f", sd=f".{sd}f")


safety.summary("WEIGHTBL").stats("mean (sd)").pipe(decimals, mean=2, sd=3)
```

### All tables of a study

`ts.subject_data` has `.pipe()` too. Every table that comes from it gets the style:

```python
study = safety.pipe(house_style)
study.summary(["WEIGHTBL", "SEX"])
```

### A function that gives something else

The function may give back anything, for example one sentence for your article:

```python
def sentence(table, group):
    return f"The mean age (SD) was {table.cell('Age (years)', group)} years."


safety.summary("AGE").stats("mean (sd)").pipe(sentence, "Placebo")
```

Or a report with a title, ready to save:

```python
import tabular_report as tr


def report(table, *titles):
    return tr.Report(table).title(*titles)


safety.summary(["AGE", "SEX"]).pipe(report, "Table 14.1.1", "Demographic data")
```

### When something is wrong

Your function must give the table back. If `return` is missing, the next step has nothing to work
with:

```{.python .error}
def forgotten(table):
    table.stats("mean (sd)")


safety.summary("AGE").pipe(forgotten).compare("Placebo")
```
