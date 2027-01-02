---
title: Tables and figures for articles and clinical trials
---

<div class="hero" markdown>
<div markdown>

# Tables and figures for articles and clinical trials

Start from a data frame and get the finished table or figure: descriptive statistics, adverse
events, survival, group comparisons and regression models, with footnotes that state the methods.

<div class="go" markdown>
[Make your first table](start.md){ .md-button .md-button--primary }
[See the examples](examples/index.md){ .md-button }
</div>

</div>
<div markdown>

```{.python .quiet}
import pandas as pd
import tabsummary as ts

lung = pd.read_csv("data/lung.csv")
names = {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"}
(
    ts.table(lung, id="patient", columns="sex", labels=names)
    .add_summary("age", stats="mean (sd)")
    .add_summary("weight_loss", stats="median (q1, q3)")
    .add_count(rows="ECOG 2 or more", where={"ecog": ">=2"})
    .add_comparison("p-value")
)
```

</div>
</div>

## Try it now

Anybody can run this program: it reads two small files from this website. Install the package first.
[Installation](install.md) helps if the command does not work.

```bash
pip install git+https://github.com/vthanik/tabsummary pandas
```

```python
import pandas as pd
import tabsummary as ts

data = "https://vthanik.github.io/tabsummary/examples/data/"
adsl = pd.read_csv(data + "adsl.csv")  # one row for each patient
adae = pd.read_csv(data + "adae.csv")  # one row for each adverse event

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(adae, where={"TRTEMFL": "Y"}, labels={"AEDECOD": "Preferred term"})
    .add_count(rows="Any adverse event")
    .add_count("AEDECOD", at_least="15%", sort="frequency")
    .title("Table 1", "Frequent adverse events")
    .add_footnote("Safety population.")
    .save("table-1.docx", "table-1.pdf", "table-1.rtf", "table-1.xlsx")
)
```

1. `ts.subject_data` says who is counted: the patients of the safety population, by treatment.
2. `.table` takes the events. Each step that begins with `add_` adds rows, columns or a note.
3. `.save` writes the files: Word, PDF, RTF and Excel.

A patient with three headaches is counted once. A patient without an event still counts in N.

The other examples read the same files from a folder: `pd.read_csv("data/lung.csv")`. To run one of them,
write the address of the website in place of `data/`, or [download the folder](data.md).

## Draw a figure of the same subjects

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")

patients = ts.subject_data(cancer, id="USUBJID", by="TRT01P")
(
    patients.plot.survival(adtte, time="AVAL", event={"CNSR": 0}, where={"PARAMCD": "OS"})
    .add_comparison("hazard ratio (ci)", "p-value", reference="Chemotherapy")
    .x_axis(label="Months")
    .y_axis(label="Alive (%)")
)
```

[All figures](guide/figures.md)

## Where to go next

| You want to | Read |
|---|---|
| Learn the ten words that most tables need | [Your first table](start.md) |
| Find the table that you need | [Which table do I need?](guide/which-table.md) |
| Start from a finished program | [Examples](examples/index.md) |
| Make the Table 1 of an article | [Table 1 in Python](guide/table-1.md) |
| Understand N, populations and pages | [Subject data and N](guide/subjects.md) |
| Look at new data first | [Get to know your data](guide/first-look.md) |
| Let an AI assistant write the program | [Use with an AI assistant](skill.md) |

## Validated against independent sources

Results are compared with SAS output, published papers and R. {{total}} expected values are recorded
with their sources. Where a source gives a different result, the reason is documented.

[How the numbers are validated](guide/proof.md)

## Installation

You type `tabsummary` to install and to import it, and you say "tabular summary". Python 3.11
or later is required, with pandas or Polars. This is a first version, not on PyPI yet, so
[Installation](install.md) shows how to get it from GitHub and how to update it.
