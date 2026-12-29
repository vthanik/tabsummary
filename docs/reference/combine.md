{{signature}}

## See also

| | |
|---|---|
| [`summary`](summary.md), [`counts`](counts.md), [`model`](model.md) | The tables that you can combine |
| [`from_numbers`](from_numbers.md) | A table from finished numbers |
| [Several tables in one](../guide/combine.md) | The guide to it |

## Parameters

`tables`
:   The tables, in the order that you want to see them. It is a dictionary. Your heading stands
    left, the table right: `{"At the start": start, "During the study": events}`.

    - Each table comes from a question of this package, such as `ts.summary`, `ts.counts`,
      `ts.model` or `ts.from_numbers`. A step like `.stats()` may follow it already.
    - A table can also be the result of another `ts.combine`.
    - A table after `.gt()` does not fit. Combine first, and style after it.
    - An empty heading, `""`, gives no line, and the rows of its table are not indented. It does not
      work with `beside=True`, where the headings tell the columns apart.

    Notes that all tables share stand once below the table. A note of one table gets your heading in
    front.

`beside`
:   Where the tables stand.

    - `False`: below each other. Your headings become rows. All tables must have the same groups, so
      give them the same `by=`, `levels=` and `total=`. If the groups have the same N in every
      table, N stands in the heading. If not, each part gets a row `N`. In a table of
      `ts.from_numbers` a group may be missing, and its cells stay blank.
    - `True`: beside each other. Your headings stand above the columns. The groups may differ, but
      at least one row must have the same name in both tables. A row that only one table has stays
      blank in the other one. A table without groups has one column, and your heading is its name.

## Examples

`adsl` has one row for each patient of a public CDISC study, `adae` one row for each adverse event,
and `adqs` one row for each visit with a memory score.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
adqs = pd.read_csv("data/adqs.csv")

safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)
start = safety.summary({"AGE": "Age (years)", "SEX": "Sex"}).stats("mean (sd)")
```

### `tables=`: your headings, and the tables

They stand below each other. All tables must have the same groups.

```python
events = safety.counts(
    adae,
    {"AEDECOD": "Adverse event"},
    where={"TRTEMFL": "Y"},
    at_least="20%",
)
both = ts.combine({"At the start": start, "During the study": events})
both
```

An empty heading gives no line. Here the first table needs none, because its rows say what they are:

```python
ts.combine({"": start, "Adverse events": events})
```

### `beside=`: next to each other

Rows with the same name stand in one line, and the groups may differ.

```python
rows = {"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"}
by_sex = safety.summary(rows, by="SEX", levels={"SEX": {"Women": "F", "Men": "M"}})
everybody = safety.summary(rows, by=None)

ts.combine({"By sex": by_sex, "All patients": everybody}, beside=True).stats(
    "mean (sd)"
)
```

Two models side by side show if the result stays the same with other predictors:

```python
births = pd.read_csv("data/births.csv")
low = {"kind": "logistic", "event": {"low_weight": "yes"}}
small = ts.model(births, **low, predictors=["smokes"])
large = ts.model(births, **low, predictors=["smokes", "age", "race"])

models = ts.combine({"Smoking": small, "With age and race": large}, beside=True)
models.stats(["odds ratio (ci)", "p"])
```

### Tables with other people

If the numbers of patients differ, each part gets a row `N` of its own:

```python
older = safety.summary({"SEX": "Sex"}, where={"AGE": ">=75"})
ts.combine({"All patients": safety.summary({"SEX": "Sex"}), "75 or older": older})
```

### A step for all tables

A step after `ts.combine` changes every table:

```python
both.precision(mean=".0f", sd=".1f", percent=".0%")
```

`.stats()`, `.compare()` and `.p_values()` work in the same way:

```python
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "High Dose"]},
)
week = {
    name: efficacy.summary(
        adqs, {"CHG": "Change of the score"}, where={"AVISIT": name}, by="TRT01P"
    )
    for name in ["Week 8", "Week 24"]
}
ts.combine(week).stats("mean (sd)").compare("Placebo").p_values()
```

A dictionary with a column goes only to the tables that have this column:

```python
both.precision({"AGE": ".2f"})
```

### A step for one table only

Write it before `ts.combine`. Only the first table gets p-values here:

```python
ts.combine({"At the start": start.p_values(), "During the study": events})
```

### Tables of finished numbers

Tables of [`ts.from_numbers`](from_numbers.md) work too. They stand below another table if their
columns have the same names as its groups. Here pandas has the means of the highest concentration of
the drug. Nobody measured it on placebo, so that cell stays blank:

```python
adpp = pd.read_csv("data/adpp.csv").merge(adsl)
highest = adpp[adpp["PARAMCD"] == "CMAX"].groupby(["PARAM", "TRT01A"], as_index=False)
peak = ts.from_numbers(
    highest["AVAL"].agg(["mean", "std"]), rows="PARAM", columns="TRT01A"
).stats("{mean:.2f} ({std:.2f})")

ts.combine({"At the start": start, "In the blood, mean (SD)": peak})
```

Beside each other, the rows must have the same names:

```python
people = adsl[adsl["SAFFL"] == "Y"]
means = people.groupby("SEX", as_index=False)[["AGE", "TRTDURD"]].mean()
ages = ts.from_numbers(means, rows="SEX").stats("Mean: {AGE:.1f}")
days = ts.from_numbers(means, rows="SEX").stats("Mean: {TRTDURD:.1f}")

ts.combine({"Age (years)": ages, "Days of treatment": days}, beside=True)
```

### Combine a combined table

First beside, then below:

```python
age = {
    name: safety.summary(
        {"AGE": "Age (years)"}, by="SEX", where={"TRT01A": name}
    ).stats("mean (sd)")
    for name in ["Placebo", "High Dose"]
}
weight = {
    name: safety.summary(
        {"WEIGHTBL": "Weight (kg)"}, by="SEX", where={"TRT01A": name}
    ).stats("mean (sd)")
    for name in ["Placebo", "High Dose"]
}
ts.combine({
    "Age": ts.combine(age, beside=True),
    "Weight": ts.combine(weight, beside=True),
})
```

### Look inside

`.cell()` finds one cell. Write your heading first, because a name can come twice:

```python
both.cell("At the start > Sex, n (%) > F", "Placebo")
```

`.rows_behind()` gives the rows of your data that a cell counts:

```python
both.rows_behind("At the start > Sex, n (%) > F", "Placebo")[["USUBJID", "SEX"]].head(3)
```

`.tables` holds the tables of all parts, with your heading in front of the name:

```python
odds = models.tables["With age and race: odds ratios"]
odds[["column", "level", "reference", "estimate", "p_value"]]
```

### When something is wrong

Below each other, the groups must be the same:

```{.python .error}
ts.combine({"By treatment": start, "By sex": by_sex})
```

Beside each other, at least one row must have the same name:

```{.python .error}
ts.combine({"At the start": start, "During the study": events}, beside=True)
```

Combine first, and style after it. A table that is already styled does not fit:

```{.python .error}
ts.combine({"At the start": start.gt()})
```
