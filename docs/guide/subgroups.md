# Subgroups

A subgroup is a part of the subjects, such as women, or those with stage III. This page shows how to put one or
several subgroups into a table. In all of them, `N` is the number of subjects in the subgroup, and the percentages are
based on it.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    levels={
        "TRT01P": ["Chemotherapy", "New drug"],
        "SEX": {"Women": "F", "Men": "M"},
    },
    labels={"SEX": "Sex", "STAGE": "Stage"},
)
response = {"rows": "Objective response", "where": {"BOR": ["CR", "PR"]}}
```

`response` holds the words of a row that several tables below share. It counts the subjects whose best response, in the
variable `BOR`, is complete (`CR`) or partial (`PR`).

| You want | Write |
|---|---|
| All subjects, then each subgroup | `subgroups=["SEX", "STAGE"]` |
| Only the subgroups, one below the other | `row_groups="SEX"` |
| The subgroups side by side | `columns=["TRT01P", "SEX"]` |
| A page for each subgroup | `pages="SEX"` |
| One subgroup alone | `where={"SEX": "F"}` in `ts.subject_data()` |

## Show all subjects and each subgroup

`subgroups` of the table repeats the rows for all subjects and for each value of the variables. Each subject is counted
once in every variable that you name, here once by sex and once by stage:

```python
efficacy.table(subgroups=["SEX", "STAGE"]).add_count(**response)
```

The row with the name of a subgroup shows its N.

A subgroup comes from a variable of the subject data. For a number such as the age, write the categories in `levels`:

```python
efficacy.table(
    subgroups="AGE",
    levels={"AGE": {"Below 65": "<65", "65 or older": ">=65"}},
    labels={"AGE": "Age (years)"},
).add_count(**response)
```

## Compare the treatments in each subgroup

`.add_comparison()` compares the treatments in all subjects and in each subgroup:

```python
efficacy.table(subgroups=["SEX", "STAGE"]).add_count(**response).add_comparison(
    "difference (ci)", "interaction p-value", reference="Chemotherapy"
)
```

A subgroup has fewer subjects than the study, so its interval is wider. A difference between two subgroups can be due to
chance. The interaction p-value tests whether the effect differs between them. It has one value for each variable.

| Result | Test of the interaction |
|---|---|
| Difference of percentages, risk ratio | Chi-square test of homogeneity, with inverse-variance weights |
| Difference of means | Linear model with treatment, subgroup and their interaction |
| Odds ratio | Logistic model with the same terms |
| Hazard ratio | Cox model with the same terms |

The same steps work for times to an event, and `stats="events/n"` keeps each subgroup on one row:

```python
(
    efficacy.table(
        adtte,
        where={"PARAMCD": "PFS"},
        subgroups=["SEX", "STAGE"],
        labels={"AVAL": "Progression-free survival"},
    )
    .add_survival(time="AVAL", time_unit="months", event={"CNSR": 0}, stats="events/n")
    .add_comparison("hazard ratio (ci)", "interaction p-value", reference="Chemotherapy")
)
```

[The complete example](../examples/subgroups.md) shows overall survival.

## Add a row group for each subgroup

`row_groups` shows the subgroups without the row for all subjects:

```python
efficacy.table(row_groups="SEX").add_count(**response)
```

Two variables make row groups within row groups, for every combination of stage and sex:

```python
efficacy.table(row_groups=["STAGE", "SEX"]).add_count(**response)
```

Combinations quickly become small. In the table above, the smallest group has 13 subjects.

## Place the subgroups side by side

`columns` takes a list. The first variable stands on top:

```python
efficacy.table(columns=["TRT01P", "SEX"]).add_count(**response)
```

To compare the treatments within each sex, put the sex on top:

```python
efficacy.table(columns=["SEX", "TRT01P"]).add_count(**response).add_comparison(
    "difference (ci)", reference="Chemotherapy"
)
```

## Make a table for each subgroup

In a study report, each subgroup often has its own page. `pages` divides the table, and N in the column headers is that
of the subgroup:

```python
by_stage = efficacy.table(
    adtte,
    where={"PARAMCD": "PFS"},
    pages="STAGE",
    labels={"AVAL": "Progression-free survival"},
).add_survival(time="AVAL", time_unit="months", event={"CNSR": 0}, times=[6, 9, 12])
by_stage
```

One `.save()` writes all pages into each file. The title stands on every page:

```{.python .skip}
by_stage.title("Progression-free survival by stage").save(
    "survival.pdf", "survival.docx", "survival.rtf", "survival.xlsx"
)
```

[The complete example](../examples/survival-stage.md) has a page header with the page number. `pages=["SEX", "STAGE"]`
makes a page for every combination.

A treatment without subjects in a subgroup keeps its column, with `N = 0`. So all pages have the same columns.

## Show one subgroup alone

For a table of women only, choose them in the subject data. This changes N:

```python
women = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"SEX": "F"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)
women.table().add_count(**response)
```

`where` in `.table()` filters records, such as adverse events, and leaves N as it is. So it refuses a variable of the
subject data:

```{.python .error}
efficacy.table(where={"SEX": "F"}).add_count(**response)
```

## Parameters

All parameters: [`table`](../reference/table.md) and [`add_comparison`](../reference/table/add_comparison.md).
