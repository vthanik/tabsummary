<img src="https://vthanik.github.io/tabular-summary/favicon.svg" alt="" width="96">

# tabular-summary

`tabular-summary` creates tables and figures for journal articles and clinical trials from a data frame:
descriptive statistics, adverse events, survival, group comparisons and regression models. The default
methods follow SAS, and the footnotes of each table state the methods that were used.

## Installation

This is a first version and it is not on PyPI yet. Install it from GitHub. The command also installs
[`tabular-report`](https://github.com/vthanik/tabular-report), which lays out the tables on pages:

```bash
pip install git+https://github.com/vthanik/tabular-summary pandas
```

Python 3.11 or later is required. Both pandas and Polars data frames are supported. The examples below read
small public files from this repository, so clone it first if you want to run them.

## A table for an article

Name the columns to describe and the grouping column. Then set the statistics, the decimal places and the
tests:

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
Percentages are based on subjects with a non-missing value.
p-value: Welch t test for Age (years).
p-value: Wilcoxon rank sum test for Weight loss (pounds).
p-value: chi-square test for ECOG 2 or more.
Abbreviations: n, number of subjects in the category; N, number of subjects in
the group; Q1, first quartile; Q3, third quartile; SD, standard deviation.
```

## A table for a clinical trial

Define the study population once. Every table then uses the same subjects and the same treatment groups. A
subject with three headaches is counted once, and a subject without an event still counts in the
denominator.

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
System organ class                                     Placebo    Low Dose  High Dose
  Preferred term                                        N = 86     N = 96     N = 72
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
Each subject is counted once per row.
Rows with at least 12% in any group are shown.
Abbreviations: N, number of subjects in the group.
```

## Save the results

```python
import tabular_report as tr

tr.Report(table).title("Table 1", "Baseline characteristics").save("table-1.pdf", "table-1.docx")
effects.numbers  # all results, without rounding
effects.gt()  # a great_tables table
```

In Jupyter, Quarto and marimo the table is displayed automatically.

## Functions

| Purpose | Function |
|---|---|
| Describe a new data set | `ts.describe()` |
| Count the values of one column | `ts.describe(data, "race")` |
| Describe and compare groups | `ts.summary()` |
| Count subjects with adverse events or other events | `ts.counts()` |
| Summarize values at each visit | `ts.over_time()` |
| Analyze the time to an event | `ts.survival()` |
| Create shift tables and cross tables | `ts.crosstab()` |
| Show the correlation of measurements | `ts.correlations()` |
| Fit a regression model | `ts.model()` |
| Create a table from existing results | `ts.from_numbers()` |
| Draw a figure | `ts.plot`, for example `ts.plot.waterfall()`. See [all figures](https://vthanik.github.io/tabular-summary/guide/figures.html) |

The tables have methods to change and extend them, such as `.stats()`, `.precision()`, `.compare()`,
`.p_values()`, `.subgroups()` and `.plot()`.

## Documentation

The website shows the output of every example: <https://vthanik.github.io/tabular-summary/>

- [Your first table in five minutes](https://vthanik.github.io/tabular-summary/start.html)
- [How the numbers are validated](https://vthanik.github.io/tabular-summary/guide/proof.html)

To build the website locally, clone `tabular-report` and `tabular-summary` into the same folder. Then run
these commands in `tabular-summary` and open `site/_site/index.html`:

```bash
uv sync --group docs
uv run python tools/build_site.py
```

## License

MIT. The example data have their own licenses, see
[SOURCES.txt](docs/examples/data/SOURCES.txt).
