{{signature}}

## See also

| | |
|---|---|
| [`summary`](summary.md), [`counts`](counts.md), [`model`](model.md) | Make the tables to combine |
| [`from_numbers`](from_numbers.md) | Table from numbers that are already calculated |
| [Combine tables and use existing results](../guide/combine.md) | User guide |

## Parameters

`tables`
:   Dictionary with a heading for each table, in the order in which they appear, for example
    `{"At baseline": baseline, "During the study": events}`.

    Each table is a `Result`, from `ts.summary`, `ts.counts`, `ts.model`, `ts.from_numbers` or
    another `ts.combine`, also after steps such as `.stats()`. A table after `.gt()` is not
    accepted. Combine first and style the result.

    An empty heading, `""`, is not shown, and the rows of its table are not indented. A list of
    tables, for example `[baseline, events]`, has no headings at all. Neither can be used with
    `beside=True`. [Example](#tables-an-empty-heading).

    If the heading is also the label of the only block of the table, it is printed once.

    A note of all tables is shown once. Any other note is preceded by the headings of its tables.

`beside`
:   Position of the tables.

    - `False`: one below the other, with the headings as rows. All tables need the same groups, so
      pass the same `by`, `levels` and `total`. N is in the heading if it is the same in all tables,
      otherwise in a row of each part. [Example](#tables-with-different-subjects). A table of
      `ts.from_numbers` may lack a group. The order of the groups is the one of the first table.
    - `True`: side by side, with the headings above the columns. The groups may differ, but the
      tables need at least one row label in common. Cells without a counterpart stay empty. A table
      without groups has a single column with the heading as its name.

## Examples

The data come from a public CDISC study. `adsl` has one row for each subject, `adae` one row for
each adverse event, and `adqs` one row for each visit with a cognitive score.

```python
import pandas as pd
import tabsummary as ts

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

### `tables=`: headings and tables

The tables are placed one below the other. They must have the same groups.

```python
events = safety.counts(
    adae,
    {"AEDECOD": "Adverse event"},
    where={"TRTEMFL": "Y"},
    at_least="20%",
)
both = ts.combine({"Baseline": start, "During the study": events})
both
```

### `tables=`: an empty heading

The first table needs no heading, because its rows are clear without one:

```python
ts.combine({"": start, "Adverse events": events})
```

With a list, no table has a heading:

```python
ts.combine([start, safety.summary({"RACE": "Race"})])
```

### `beside=`: place tables side by side

The tables are placed side by side. Rows with the same label are aligned, and the groups may
differ.

```python
rows = {"AGE": "Age (years)", "WEIGHTBL": "Weight (kg)"}
by_sex = safety.summary(rows, by="SEX", levels={"SEX": {"Women": "F", "Men": "M"}})
everybody = safety.summary(rows, by=None)

ts.combine({"By sex": by_sex, "All patients": everybody}, beside=True).stats(
    "mean (sd)"
)
```

Two models side by side show whether an estimate changes with other predictors:

```python
births = pd.read_csv("data/births.csv")
low = {"kind": "logistic", "event": {"low_weight": "yes"}}
small = ts.model(births, **low, predictors=["smokes"])
large = ts.model(births, **low, predictors=["smokes", "age", "race"])

models = ts.combine({"Smoking": small, "With age and race": large}, beside=True)
models.stats(["odds ratio (ci)", "p"])
```

### Tables with different subjects

If the numbers of subjects differ, each part has its own row `N`:

```python
older = safety.summary({"SEX": "Sex"}, where={"AGE": ">=75"})
parts = ts.combine({"All patients": safety.summary({"SEX": "Sex"}), "75 or older": older})
parts
```

`.texts()` changes the label of these rows, and `.show_n(False)` removes them. A text such as
`.show_n("(N={n})")` is only for an N in the heading, and raises an error here:

```python
parts.texts({"N": "Number of patients"})
```

### Change all tables

A method that you call on the result applies to all tables. `.subgroups()` and `.plot()` are for a single
table, before `ts.combine`:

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

A dictionary applies only to the tables that contain the column:

```python
both.precision({"AGE": ".2f"})
```

### Change one table

To change one table, call the method before `ts.combine`. Here, only the first table has
p-values:

```python
ts.combine({"Baseline": start.p_values(), "During the study": events})
```

### Combine tables of finished numbers

Tables of [`ts.from_numbers`](from_numbers.md) can be combined too. To place them below another
table, their columns must have the names of its groups. In this example, pandas calculates the
mean maximum concentration of the drug. It was not measured in the placebo group, so this cell
stays empty:

```python
adpp = pd.read_csv("data/adpp.csv").merge(adsl)
highest = adpp[adpp["PARAMCD"] == "CMAX"].groupby(["PARAM", "TRT01A"], as_index=False)
peak = ts.from_numbers(
    highest["AVAL"].agg(["mean", "std"]), rows="PARAM", columns="TRT01A"
).stats("{mean:.2f} ({std:.2f})")

ts.combine({"Baseline": start, "In the blood, mean (SD)": peak})
```

Side by side, the row labels must match:

```python
people = adsl[adsl["SAFFL"] == "Y"]
means = people.groupby("SEX", as_index=False)[["AGE", "TRTDURD"]].mean()
ages = ts.from_numbers(means, rows="SEX").stats("Mean: {AGE:.1f}")
days = ts.from_numbers(means, rows="SEX").stats("Mean: {TRTDURD:.1f}")

ts.combine({"Age (years)": ages, "Days of treatment": days}, beside=True)
```

### Combine a combined table

First side by side, then one below the other:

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

### Get one of the tables

`.cell()` returns one cell. Put the heading of the part in front, because labels can occur in
several parts:

```python
both.cell("Baseline > Sex, n (%) > F", "Placebo")
```

`.rows_behind()` returns the rows of your data that a cell counts:

```python
both.rows_behind("Baseline > Sex, n (%) > F", "Placebo")[["USUBJID", "SEX"]].head(3)
```

`.tables` contains the data frames of all parts. Their names start with the heading of the part:

```python
odds = models.tables["With age and race: odds ratios"]
odds[["column", "level", "reference", "estimate", "p_value"]]
```

### Errors

For tables one below the other, the groups must be the same:

```{.python .error}
ts.combine({"By treatment": start, "By sex": by_sex})
```

For tables side by side, at least one row label must match:

```{.python .error}
ts.combine({"Baseline": start, "During the study": events}, beside=True)
```

Combine the tables first and call `.gt()` afterwards. A table after `.gt()` cannot be combined.
