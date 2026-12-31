<h1 align="center">
  <a href="https://vthanik.github.io/tabsummary/">
    <img src="https://vthanik.github.io/tabsummary/favicon.svg" alt="" width="96">
  </a>
  <br>
  tabsummary
</h1>

<p align="center">
  <b>Documentation</b>:
  <a href="https://vthanik.github.io/tabsummary/start.html">Get started</a>
  -
  <a href="https://vthanik.github.io/tabsummary/guide/which-table.html">User guide</a>
  -
  <a href="https://vthanik.github.io/tabsummary/examples/">Examples</a>
  -
  <a href="https://vthanik.github.io/tabsummary/reference/">API reference</a>
  |
  <a href="https://vthanik.github.io/tabsummary/changelog.html">Changelog</a>
</p>

## tabsummary: tables and figures for clinical trials and journal articles

tabsummary turns a pandas or Polars data frame into a finished table. It calculates the numbers, runs the
tests and writes footnotes that name the methods. The default methods follow SAS. Key features are:

- **Descriptive tables**: `ts.summary()` describes and compares groups, for example for a
  [Table 1](https://vthanik.github.io/tabsummary/guide/table-1.html), and `ts.describe()` gives a first look at new data
- **Adverse events**: `ts.counts()` counts each subject once, with the denominator from the study population,
  for example [from ADaM data](https://vthanik.github.io/tabsummary/guide/adverse-events-adam.html)
- **Survival and models**: `ts.survival()` for the time to an event, `ts.model()` for regression models and MMRM
- **Visits and shifts**: `ts.over_time()` for values at each visit, `ts.crosstab()` for shift tables
- **Figures**: `ts.plot` draws forest, waterfall, Kaplan-Meier and
  [other figures](https://vthanik.github.io/tabsummary/guide/figures.html)
- **Files**: PDF, Word and RTF through [`tabreport`](https://github.com/vthanik/tabreport), and a live table in
  Jupyter, Quarto and marimo
- **Checked against SAS**: we ran 4,050 numbers in SAS 9.4 and
  [explain each one that differs](https://vthanik.github.io/tabsummary/guide/proof.html)

Say the name as "tabular summary". You type it as `tabsummary`. If you know gtsummary from R, start with
[the functions side by side](https://vthanik.github.io/tabsummary/guide/gtsummary.html).

## tabsummary in action

The examples read small public files from this repository. To run one without a copy of the repository, write
`https://vthanik.github.io/tabsummary/examples/data/` in place of `docs/examples/data/`.

### A table for an article

Name the columns to describe and the grouping column. Then set the statistics, the decimal places and the
tests:

```python
import pandas as pd
import tabsummary as ts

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
ECOG 2 or more, n (%)                  30 (22%)          21 (23%)          0.80
───────────────────────────────────────────────────────────────────────────────
Weight loss (pounds): missing in 14 subjects (Men: 10, Women: 4).
Percentages are based on subjects with a non-missing value.
p-value: Welch t test for Age (years).
p-value: Wilcoxon rank sum test for Weight loss (pounds).
p-value: chi-square test for ECOG 2 or more.
```

### A table for a clinical trial

Define the study population once, and every table uses the same subjects and treatment groups. A subject
with three headaches is counted once. A subject without an event still counts in the denominator.

```python
adsl = pd.read_csv("docs/examples/data/adsl.csv")
adae = pd.read_csv("docs/examples/data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

effects = safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="12%",
)
print(effects)
```

```text
─────────────────────────────────────────────────────────────────────────────────────
                                                       Placebo    Low Dose  High Dose
System organ class                                      N = 86     N = 96     N = 72
  Preferred term                                        n (%)      n (%)      n (%)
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
Each subject is counted once in each row and can be in more than one row.
Preferred term: rows with at least 12% in any group are shown.
```

### Save the results

```python
import tabreport as tr

tr.Report(table).title("Table 1", "Baseline characteristics").save("table-1.pdf", "table-1.docx")
effects.numbers  # all results, without rounding
effects.gt()  # a great_tables table
```

## Installation

tabsummary is not on PyPI yet. Install it from GitHub, together with pandas or Polars:

```sh
pip install git+https://github.com/vthanik/tabsummary pandas
```

It needs Python 3.11 or later. [Installation](https://vthanik.github.io/tabsummary/install.html) explains each step,
also for Windows, uv and Jupyter, and how to update. This is a first version, and names can still change until version 1.0.

## Use it with an AI assistant

The package has a skill: text files that tell Claude Code, Codex, Cursor and other assistants how to use it.

```text
/plugin install tabsummary --marketplace vthanik/tabsummary
```

That line is for Claude Code. For the others, type `npx skills add vthanik/tabsummary` in a terminal. Then ask in
plain words. [Prompts to copy](https://vthanik.github.io/tabsummary/skill.html) are on the website.

## Contributing

If a number or a table looks wrong, [open an issue](https://github.com/vthanik/tabsummary/issues) with the
smallest data frame that shows it.

<details>
<summary><b>Run the tests and build the website</b></summary>

```sh
git clone https://github.com/vthanik/tabsummary
cd tabsummary
uv sync --all-groups
uv run pytest -n 4
uv run python tools/build_site.py
```

The website is then in `site/_site/index.html`.

</details>

## License

tabsummary is licensed under the [MIT License](LICENSE). The example data have their own licenses, listed in
[SOURCES.txt](docs/examples/data/SOURCES.txt).
