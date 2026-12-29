# Several tables in one, and finished numbers

## Put two tables below each other

`ts.combine` takes a dictionary: your heading first, then the table.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
patients = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)

start = patients.summary({"AGE": "Age (years)", "SEX": "Sex"}).stats("mean (sd)")
response = patients.summary(
    {"BOR": "Response"}, levels={"BOR": ["CR", "PR", "SD", "PD", "NE"]}
)

both = ts.combine({"At the start": start, "At the end": response})
both
```

Both tables must have the same groups.

## Change all of them, or only one

A step after `ts.combine` reaches every table. For one table only, write the step before it. Above,
`.stats("mean (sd)")` belongs to the first table alone. Here `.precision()` changes both:

```python
both.precision(percent=".0%", mean=".0f", sd=".1f")
```

## Put them beside each other

Now the groups may differ. Rows with the same name stand in one line.

```python
rows = {"AGE": "Age (years)", "ECOG": "ECOG score"}

ts.combine(
    {
        "By treatment": patients.summary(rows).stats("mean (sd)"),
        "By sex": patients.summary(
            rows, by="SEX", levels={"SEX": {"Women": "F", "Men": "M"}}
        ).stats("mean (sd)"),
    },
    beside=True,
)
```

## Use numbers that are finished

Sometimes the numbers come from SAS or R, or from a published paper. Put them in a data frame with
one row for each cell, and `ts.from_numbers` makes the table. Nothing is calculated again.

```python
numbers = pd.DataFrame({
    "quartile": ["Q1", "Median", "Q3"] * 2,
    "arm": ["Drug"] * 3 + ["Placebo"] * 3,
    "estimate": [4.1, 9.8, 17.2, 2.9, 6.4, 11.8],
    "low": [3.2, 8.1, 14.0, 2.2, 5.1, 9.9],
    "high": [5.3, 11.6, 21.5, 3.6, 7.9, 14.4],
})

ts.from_numbers(numbers, rows="quartile", columns="arm").stats(
    "{estimate:.1f} ({low:.1f}, {high:.1f})"
)
```

The words in curly brackets are the names of your columns. `:.1f` asks for one digit after the point.

### Add the N, and rows below a row

`group_n=` puts the number of people into the headings.

Here `rows=` names two columns, and the second one stands under the first. Where the second is empty,
the numbers stand in the row of the first:

```python
people = pd.DataFrame({
    "set": ["Randomized", "Treated", "Not treated", "Not treated", "Not treated"] * 2,
    "why": ["", "", "", "Withdrew", "Other reason"] * 2,
    "arm": ["Placebo"] * 5 + ["Drug"] * 5,
    "n": [88, 86, 2, 2, 0, 99, 96, 3, 2, 1],
    "percent": [100, 97.7, 2.3, 2.3, 0, 100, 97.0, 3.0, 2.0, 1.0],
})

ts.from_numbers(
    people,
    rows=["set", "why"],
    columns="arm",
    group_n={"Placebo": 88, "Drug": 99},
).stats("{n} ({percent:.1f})")
```

Nobody prints as `0`, as in every table of the package. `.stats(..., zero="0 (0.0)")` changes that.

### Give one row its own cells

Drug concentrations often mix a mean in one row and a median in the next. Write a dictionary: first
the column with the names of the rows, then the row.

```python
drug = pd.DataFrame({
    "Parameter": ["Cmax (ug/mL)", "tmax (h)"] * 2,
    "arm": ["Low"] * 2 + ["High"] * 2,
    "n": [40, 40, 38, 38],
    "mean": [51.2, None, 103.4, None],
    "sd": [12.1, None, 20.3, None],
    "median": [None, 2.0, None, 1.5],
    "min": [None, 0.5, None, 0.5],
    "max": [None, 6.0, None, 4.0],
})

ts.from_numbers(drug, rows="Parameter", columns="arm").stats({
    "Parameter": {
        "Cmax (ug/mL)": ["n: {n}", "Mean (SD): {mean:.1f} ({sd:.1f})"],
        "tmax (h)": ["n: {n}", "Median (min, max): {median:.1f} ({min:.1f}, {max:.1f})"],
    }
})
```

### Leave a cell blank

An empty number prints `NE`, "not estimable". `no_value=""` leaves the cell blank:

```python
quartiles = pd.DataFrame({
    "quartile": ["Q1", "Median", "Q3"] * 2,
    "arm": ["Drug"] * 3 + ["Placebo"] * 3,
    "months": [4.1, 9.8, None, 2.9, 6.4, 11.8],
})

ts.from_numbers(quartiles, rows="quartile", columns="arm").stats(
    "{months:.1f}", no_value=""
)
```

## Parameters

[`ts.combine`](../reference/combine.md) and [`ts.from_numbers`](../reference/from_numbers.md).
