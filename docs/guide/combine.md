# Combine tables and use existing results

## Stack two tables

`ts.combine` takes a dictionary with a heading for each table:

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

both = ts.combine({"Baseline": start, "Response": response})
both
```

Both tables must have the same groups.

## Change all tables or only one

A method called after `ts.combine` applies to every table. To change a single table, call the method
before you combine. Above, `.stats("mean (sd)")` applies only to the first table. Here `.precision()`
applies to both:

```python
both.precision(percent=".0%", mean=".0f", sd=".1f")
```

## Place tables side by side

With `beside=True` the groups can differ. Rows with the same label share one line:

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

## Create a table from existing results

Results can come from SAS, from R or from a published article. Put them in a data frame with one row per
cell, and `ts.from_numbers` creates the table. It does not calculate anything.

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

The names in curly brackets are the columns of the data frame. `:.1f` shows one decimal place.

### Add group sizes and nested rows

`group_n` adds the number of subjects to the column headings.

`rows` names two columns here, and the second is nested below the first. Rows in which the second is
empty hold the results of the upper level:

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

A count of zero is shown as `0`, as in all tables of the package. `.stats(..., zero="0 (0.0)")` changes
this.

### Different statistics for each row

Pharmacokinetic tables often have a mean for one parameter and a median for the next. Use a nested
dictionary: the column with the row labels, then the row.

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

### Leave missing cells blank

A missing value is shown as `NE` (not estimable). `no_value=""` leaves the cell blank:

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
