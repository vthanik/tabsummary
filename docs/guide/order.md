# Order, names and joined groups

Three words change the columns and rows of a table without a change in your data: `levels=`,
`pool=` and `total=`. They work in `ts.subject_data` and in every call.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
```

## Put the values in your order

Write a list. What you name is what you get, in that order:

```python
ts.summary(adsl, ["SEX"], by="TRT01A", levels={
    "TRT01A": ["High Dose", "Low Dose", "Placebo"],
    "SEX": ["M", "F"],
})
```

If you write nothing, the package looks for an order in this way:

1. The order that the column itself has, such as a pandas `Categorical`.
2. A number column with the same name and an N. `TRT01A` follows `TRT01AN`, and `AVISIT`
   follows `AVISITN`. Each text must have exactly one number.
3. From A to Z, with numbers by size: Week 2 stands before Week 10.

## Give the values a better name

Use a dictionary. Your text stands first, then the value in the data:

```python
ts.summary(adsl, ["SEX"], by="TRT01A", levels={
    "SEX": {"Women": "F", "Men": "M"},
})
```

## Join two values

A list behind your text joins them:

```python
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels={
    "RACE": {"White": "White", "Another": ["Black", "American Indian"]},
})
```

## Join two groups

`pool=` adds a column. The two single columns stay:

```python
ts.summary(
    adsl,
    {"AGE": "Age (years)"},
    by="TRT01A",
    pool={"Any dose": ["Low Dose", "High Dose"]},
    total=True,
).stats("mean (sd)")
```

A subject who is in both groups counts once in the joined column. That happens in studies
where people change treatment.

`total=True` adds a column for everybody. Write a text if you want another heading:
`total="All patients"`.

## Two headings, one above the other

Name two columns in `by=`, the upper heading first:

```python
ts.summary(adsl, {"AGE": "Age (years)"}, by=["TRT01A", "SEX"]).stats("mean (sd)")
```

## Show a value that nobody has

What you write in `levels=` always prints, with a 0 if nobody has it. So an empty category is
no surprise for the reader:

```python
ts.summary(adsl, {"RACE": "Race"}, by="TRT01A", levels={
    "RACE": ["White", "Black", "American Indian", "Asian"],
})
```

If you leave a value out of the list, its people are not lost in silence. A note below the
table counts them.

## Pick rows with `where=`

The same dictionary works for `where=`, `flags=` and `at_risk=`.

| You write | It means |
|---|---|
| `{"SEX": "F"}` | Exactly this value |
| `{"RACE": ["White", "Black"]}` | One of these |
| `{"AGE": ">=65"}` | At least 65 |
| `{"AGE": ">=18, <65"}` | Both must be true |
| `{"SEX": "F", "AGE": ">=65"}` | Both columns must fit |
| `{"DTHFL": None}` | The cell is empty |

A word that is not in your data stops the call if it looks like a typing mistake:

```{.python .error}
ts.summary(adsl, ["AGE"], where={"RACE": "white"})
```
