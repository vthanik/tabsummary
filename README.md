# tabular-summary

Give it your data frame and the names of your columns, and it makes the table: who the patients
are, how many had an adverse event, how long they lived, what explains the result. It calculates as
SAS does, compares the groups, and writes a note that says how each number was made. It is for
journal articles and for clinical trials.

## Install it

The package is a first version, and not on PyPI yet. This line installs it from GitHub, together with
[`tabular-report`](https://github.com/vthanik/tabular-report), which puts the tables on pages:

```bash
pip install git+https://github.com/vthanik/tabular-summary pandas
```

You need Python 3.11 or newer. It works with pandas and with Polars. The examples below read small public
files from this folder, so download it first if you want to run them.

## A table for an article

Name the columns to describe, and the column with the groups. Then change what you want, one step at
a time.

```python
import pandas as pd
import tabular_summary as ts

lung = pd.read_csv("docs/examples/data/lung.csv")

table = (
    ts.summary(
        lung,
        {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
        by="sex",
        flags={"ECOG 2 or more": {"ecog": ">=2"}},
    )
    .stats({"age": "mean (sd)", "weight_loss": "median (q1, q3)"})
    .precision(percent=".0%", p=".2f")
    .p_values()
)
print(table)
```

```text
───────────────────────────────────────────────────────────────────────────────
                                             Men              Women
                                           N = 138            N = 90        p
───────────────────────────────────────────────────────────────────────────────
Age (years), mean (SD)                 63.3 (9.14)       61.1 (8.85)       0.06
Weight loss (pounds), median (Q1, Q3)   8.0 (0.5, 19.0)   4.0 (0.0, 11.0)  0.03
Weight loss (pounds), missing          10                 4
ECOG 2 or more, n (%)                  30 (22%)          21 (23%)          0.80
───────────────────────────────────────────────────────────────────────────────
100% is everybody with a value.
p-value: Welch t test for Age (years).
p-value: Wilcoxon rank sum test for Weight loss (pounds).
p-value: Chi-square test for ECOG 2 or more.
```

## A table for a trial

Say once who the subjects are. Every table then counts the same people, in the same groups. A patient
with three headaches counts once, and a patient without any still belongs to the 100%.

```python
adsl = pd.read_csv("docs/examples/data/adsl.csv")
adae = pd.read_csv("docs/examples/data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

effects = safety.counts(
    adae,
    {"AEBODSYS": "Class", "AEDECOD": "Term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="12%",
)
print(effects)
```

```text
─────────────────────────────────────────────────────────────────────────────────────
Class                                                  Placebo    Low Dose  High Dose
  Term                                                  N = 86     N = 96     N = 72
─────────────────────────────────────────────────────────────────────────────────────
Any adverse event                                     65 (75.6)  84 (87.5)  68 (94.4)
General disorders and administration site conditions  21 (24.4)  51 (53.1)  36 (50.0)
  Application site pruritus                            6 ( 7.0)  23 (24.0)  21 (29.2)
  Application site erythema                            3 ( 3.5)  13 (13.5)  14 (19.4)
  Application site irritation                          3 ( 3.5)   9 ( 9.4)   9 (12.5)
Skin and subcutaneous tissue disorders                20 (23.3)  39 (40.6)  39 (54.2)
  Pruritus                                             8 ( 9.3)  21 (21.9)  25 (34.7)
  Erythema                                             8 ( 9.3)  14 (14.6)  14 (19.4)
  Rash                                                 5 ( 5.8)  13 (13.5)   8 (11.1)
Nervous system disorders                               8 ( 9.3)  22 (22.9)  23 (31.9)
  Dizziness                                            2 ( 2.3)   9 ( 9.4)  10 (13.9)
─────────────────────────────────────────────────────────────────────────────────────
Each subject counts once in a line.
Shown: lines with at least 12% in one group.
```

## Take it with you

```python
import tabular_report as tr

tr.Report(table).title("Table 1", "Patients at the start").save("table-1.pdf", "table-1.docx")
effects.numbers  # every number, not rounded
effects.gt()  # a great_tables table
```

In Jupyter, Quarto and marimo the table shows itself.

## What it can do

| Question | Call |
|---|---|
| What is in my data? | `ts.describe()` |
| How often does each value occur? | `ts.describe(data, "race")` |
| What do the groups look like? | `ts.summary()` |
| How many people had it? | `ts.counts()` |
| How do values change over time? | `ts.over_time()` |
| How long until it happened? | `ts.survival()` |
| Who moved from one category to another? | `ts.crosstab()` |
| What explains the result? | `ts.model()` |
| I have the numbers already | `ts.from_numbers()` |
| How does it look as a figure? | `ts.plot`, for example `ts.plot.waterfall()`. See [all figures](https://vthanik.github.io/tabular-summary/guide/figures.html) |

Each one can be followed by `.stats()`, `.precision()`, `.compare()`, `.p_values()`, `.subgroups()`
and `.plot()`.

## Read more

The website shows each table and figure below its code: <https://vthanik.github.io/tabular-summary/>

- [Your first table in five minutes](https://vthanik.github.io/tabular-summary/start.html)
- [How we know the numbers are right](https://vthanik.github.io/tabular-summary/guide/proof.html)

To build the website on your computer, put the folders `tabular-report` and `tabular-summary` beside
each other. Then type this in `tabular-summary`, and open `site/_site/index.html`:

```bash
uv sync --group docs
uv run python tools/build_site.py
```

## Licence

MIT. The data of the examples have their own licences, see
[SOURCES.txt](docs/examples/data/SOURCES.txt).
