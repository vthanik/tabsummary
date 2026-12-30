# Subgroups

A subgroup is a part of the subjects, such as women, or patients who receive their second treatment. This
page shows how to put one or several subgroups into a table. In all of them, `N` is the number of subjects
in the subgroup, and the percentages are based on it.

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
)
response = {"Objective response": {"BOR": ["CR", "PR"]}}
```

`response` counts the patients whose best response, in the column `BOR`, is complete (`CR`) or partial
(`PR`). In this table, the groups come from the column `TRT01P`, and the subgroups from the columns
`SEX` and `STAGE`:

| You want | Write |
|---|---|
| A section for each subgroup, one below the other | `within="SEX"` |
| The subgroups beside each other | `by=["TRT01P", "SEX"]` |
| A table or a page for each subgroup | `efficacy.split_by("SEX")` |
| Several kinds of subgroup in one table | `ts.combine({...})` |
| The treatment effect in each subgroup | `.subgroups(["SEX", "STAGE"])` |

## Add a section for each subgroup

```python
efficacy.summary(flags=response, within="SEX")
```

The row with the name of the subgroup shows its N. Two columns make sections within sections:

```python
efficacy.summary(flags=response, within=["STAGE", "SEX"])
```

## Place the subgroups beside each other

```python
efficacy.summary(flags=response, by=["TRT01P", "SEX"])
```

N is that of each subgroup. To show the N of the treatment as well, write `{n}` in the text of the upper
heading:

```python
efficacy.summary(flags=response, by=["TRT01P", "SEX"]).texts(
    {
        "Chemotherapy": "Chemotherapy (N = {n})",
        "New drug": "New drug (N = {n})",
    }
)
```

## Make a table for each subgroup

In a study report, each subgroup often has its own page. `split_by` divides the subjects. It returns a
dictionary with the subjects of each subgroup, and N in the column headings is that of the subgroup:

```python
stages = efficacy.split_by("STAGE")
stages["III"].survival(
    adtte,
    time={"AVAL": "Progression-free survival (months)"},
    event={"CNSR": 0},
    where={"PARAMCD": "PFS"},
    at=[6, 9, 12],
)
```

A loop makes all pages and saves them in one document ("page by"):

```{.python .skip}
import tabreport as tr

reports = []
for stage, patients in efficacy.split_by("STAGE").items():
    table = patients.summary(flags=response)
    reports.append(tr.Report(table).title("Objective response", f"Stage: {stage}"))
tr.save(reports, "response.pdf")
```

[The complete example](../examples/survival-stage.md) shows progression-free survival.

A treatment without subjects in a subgroup keeps its column, with `N = 0`. So all pages have the same
columns.

## Use several subgroups

There are two ways, and they answer different questions.

**One after the other**: first by sex, then by stage. Each subject is counted once for each kind of
subgroup. `ts.combine` puts the tables into one:

```python
ts.combine(
    {
        "Sex": efficacy.summary(flags=response, within="SEX"),
        "Stage": efficacy.summary(flags=response, within="STAGE"),
    }
)
```

**Every combination**: women with stage III, women with stage IV, and so on. Pass a list to `split_by`.
The key of each part is then a pair:

```python
parts = efficacy.split_by(["SEX", "STAGE"])
list(parts)
```

```python
parts["Women", "IV"].summary(flags=response)
```

Combinations quickly become small. With 160 patients, two sexes, two stages and three ECOG scores, some
have fewer than ten patients in a treatment group.

## Compare the treatments in each subgroup

`.subgroups()` estimates the treatment effect in all subjects and in each subgroup:

```python
efficacy.survival(
    adtte, time="AVAL", event={"CNSR": 0}, where={"PARAMCD": "PFS"}
).compare("Chemotherapy", "hazard ratio (ci)").subgroups(["SEX", "STAGE"], interaction=True)
```

A subgroup has fewer patients than the study, so its interval is wider. A difference between two
subgroups can be due to chance. The p-value for interaction tests whether the effect differs between them.
