---
description: The tables and figures that an article about a randomized trial needs, as the CONSORT 2025 guideline asks for them, each with a short Python program.
---

# Tables for an article

An article about a randomized trial needs the same few tables and figures every time. The CONSORT 2025 guideline lists
what each of them must say: [the checklist with
examples](https://equator-network.org/reporting-guidelines/consort/CONSORT_2025_expanded.pdf). This page has one short
program for each item. Copy it and replace the variables with your own.

| CONSORT item | The reader wants to know | You make |
|---|---|---|
| 22 | How many took part, stopped and were analyzed | [A flow diagram](#who-took-part) |
| 25 | Who the participants were | [Table 1](#who-the-participants-were) |
| 26 | What the treatment did | [Table 2](#what-the-treatment-did) |
| 27 | What harm was seen | [Table 3](#what-harm-was-seen) |
| 28 | If the effect differs between subgroups | [A table of subgroups](#the-effect-in-subgroups) |

All programs use one trial: 160 patients, half of them with a new drug.

```python
import pandas as pd
import tabsummary as ts

patients = pd.read_csv("data/cancer_adsl.csv")  # one row for each patient
events = pd.read_csv("data/cancer_adae.csv")  # one row for each adverse event

trial = ts.subject_data(
    patients,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    labels={"AGE": "Age (years)", "SEX": "Sex", "STAGE": "Stage"},
)
```

Polars works the same: write `import polars as pl` and `pl.read_csv`. Where the programs differ, you
see two tabs.

## Who took part

`ts.plot.flow` counts the patients in each group. Only the numbers before the trial are typed, because these people are
not in the data:

```python
ts.plot.flow(
    patients,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
    assessed=214,
    excluded={"Did not meet the criteria": 41, "Declined": 13},
    analyzed={"ITTFL": "Y"},
).theme("journal").title("Figure 1", "Participants of the trial")
```

[Flow diagram](figures/flow.md) shows the boxes for stopped treatment and lost patients.

## Who the participants were

Print the mean with its standard deviation, or the median with both quartiles if the values are skewed. A standard error
is not a description of the patients. In a randomized trial leave out the p-values, because the groups differ by chance
alone:

```python
(
    trial.table(total="All patients", levels={"SEX": {"Women": "F", "Men": "M"}})
    .add_summary("AGE", stats="mean (sd)")
    .add_count("SEX", "STAGE")
    .theme("journal")
    .title("Table 1", "Patients at baseline")
)
```

If a variable has missing values, add `"missing"` to its statistics. [Table 1](table-1.md) explains each step.

## What the treatment did

Give the result of each group, the effect and its 95% confidence interval. For an outcome with two values, CONSORT wants
both the difference and the ratio:

```python
(
    trial.table()
    .add_count(rows="Response", where={"BOR": ["CR", "PR"]}, stats="n/N (%)")
    .add_comparison("difference (ci)", "risk ratio (ci)", reference="Chemotherapy")
    .theme("journal")
    .title("Table 2", "Response to treatment")
    .add_footnote("Response: complete or partial response.")
)
```

For time to an event use `add_survival` and a hazard ratio: [Survival](survival.md).

## What harm was seen

Count patients, not only events, and print the number of patients at risk. It stands in the label of each group:

```python
(
    trial.table(events, labels={"AEDECOD": "Event"})
    .add_count(rows={"Any adverse event": {}, "Any serious event": {"AESER": "Y"}})
    .add_count("AEDECOD", at_least="10%", sort="frequency")
    .theme("journal")
    .title("Table 3", "Adverse events")
)
```

## The effect in subgroups

Show the numbers and the effect in every subgroup that was planned. The p-value for interaction tells if the effect
differs. A small p-value in one subgroup alone does not:

```python
(
    trial.table(subgroups=["SEX", "STAGE"], levels={"SEX": {"Women": "F", "Men": "M"}})
    .add_count(rows="Response", where={"BOR": ["CR", "PR"]}, stats="n/N (%)")
    .add_comparison("odds ratio (ci)", "interaction p-value", reference="Chemotherapy")
    .theme("journal")
    .title("Table 4", "Response in subgroups")
)
```

## Some rows of the data

An article about a method or a data set often shows a few rows. `tr.Report` prints them as they are:

=== "pandas"

    ```python
    rows = patients[["USUBJID", "TRT01P", "AGE", "SEX", "STAGE", "BOR"]].head(5)
    ```

=== "Polars"

    ```python
    rows = patients.select("USUBJID", "TRT01P", "AGE", "SEX", "STAGE", "BOR").head(5)
    ```

```python
import tabreport as tr

tr.Report(rows).theme("journal").title("Table 5", "First five patients")
```

## Save them for the journal

Most journals want a Word file with real tables and not pictures. Add a line such as this one to the end of each table:

```{.python .skip}
.save("table-1.docx")
```

### LaTeX

If you write the article in LaTeX, give the file the ending `.tex`. This needs the package `great_tables`:

```{.python .skip}
.save("table1.tex")
```

Put the file where the table belongs in your article:

```latex
\usepackage{booktabs, caption}   % once, at the top of the article
\input{table1.tex}
```

The table takes the font of the article, and the title and the notes are as wide as the table. If LaTeX says `Overfull`,
the table is wider than the text: write `\small` behind `\centering` in the file, or print fewer columns. LaTeX stops at
some signs, such as ✓. A warning names them when you save.

Save a figure as `.pdf` and write `\includegraphics{figure1.pdf}`.

### The rules of the journal

Read the rules of your journal before you send the files. They differ in small things, for example the sign of a
footnote or the decimals of a p-value.

## Next steps

- [Table 1](table-1.md), step by step
- [Compare groups](compare.md): which test and which interval is used
- [Change the look](style.md): lines, fonts, labels and pages
