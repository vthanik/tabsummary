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
(
    ts.summary(
        lung,
        {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
        by="sex",
        flags={"ECOG 2 or more": {"ecog": ">=2"}},
    )
    .stats({"age": "mean (sd)", "weight_loss": "median (q1, q3)"})
    .precision(sd="data+1", percent=".0%", p=".2f")
    .p_values()
)
```

</div>
</div>

## Try it now

Anybody can run this: the example data are on this website, so there is nothing to download. Install the
package, copy the program and run it. [Installation](install.md) helps if the first command does not work.

```bash
pip install git+https://github.com/vthanik/tabsummary pandas
```

```python
import pandas as pd
import tabsummary as ts

data = "https://vthanik.github.io/tabsummary/examples/data/"
adsl = pd.read_csv(data + "adsl.csv")

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
safety.summary({"AGE": "Age (years)", "SEX": "Sex"}).stats({"AGE": "mean (sd)"})
```

The other examples read the same files from a folder: `pd.read_csv("data/lung.csv")`. To run one of them,
write the address of the website in place of `data/`, or [download the folder](data.md).

## Build a table one step at a time

Start with one call and refine the table step by step. The highlighted lines are new.

=== "1. Data"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="5"}
    import pandas as pd
    import tabsummary as ts

    lung = pd.read_csv("data/lung.csv")
    ts.summary(lung, ["age", "weight_loss"], by="sex")
    ```

    Name the columns to describe and the grouping column. Statistics and decimal places have
    sensible defaults.

    </div>
    <div markdown>

    ```{.python .quiet}
    ts.summary(lung, ["age", "weight_loss"], by="sex")
    ```

    </div>
    </div>

=== "2. Labels"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="3 4 5 6 8"}
    ts.summary(
        lung,
        {
            "age": "Age (years)",
            "weight_loss": "Weight loss (pounds)",
        },
        by="sex",
        flags={"ECOG 2 or more": {"ecog": ">=2"}},
    )
    ```

    Give each row a label. `flags` adds a row that counts the patients who meet a condition.

    </div>
    <div markdown>

    ```{.python .quiet}
    step = ts.summary(
        lung,
        {"age": "Age (years)", "weight_loss": "Weight loss (pounds)"},
        by="sex",
        flags={"ECOG 2 or more": {"ecog": ">=2"}},
    )
    step
    ```

    </div>
    </div>

=== "3. Statistics"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="3 4 5 6"}
    (
        ts.summary(lung, {...}, by="sex", flags={...})
        .stats({
            "age": "mean (sd)",
            "weight_loss": "median (q1, q3)",
        })
    )
    ```

    Write each cell as it should appear in the table.

    </div>
    <div markdown>

    ```{.python .quiet}
    step = step.stats({"age": "mean (sd)", "weight_loss": "median (q1, q3)"})
    step
    ```

    </div>
    </div>

=== "4. Precision"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="4"}
    (
        ts.summary(lung, {...}, by="sex", flags={...})
        .stats({...})
        .precision(sd="data+1", percent=".0%")
    )
    ```

    Set the decimal places. `"data+1"` is one more than the data have.

    </div>
    <div markdown>

    ```{.python .quiet}
    step = step.precision(sd="data+1", percent=".0%")
    step
    ```

    </div>
    </div>

=== "5. Compare"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="5"}
    (
        ts.summary(lung, {...}, by="sex", flags={...})
        .stats({...})
        .precision(sd="data+1", percent=".0%", p=".2f")
        .p_values()
    )
    ```

    The default test matches the statistic: a t test for a mean, a rank sum test for a median and
    a chi-square test for a percentage. The footnotes name the tests.

    </div>
    <div markdown>

    ```{.python .quiet}
    step.precision(p=".2f").p_values()
    ```

    </div>
    </div>

=== "6. Files"

    ```{.python .skip hl_lines="3 4 5"}
    import tabreport as tr

    table = ts.summary(lung, {...}, by="sex", flags={...}).stats({...}).p_values()
    report = tr.Report(table).title("Table 1", "Patients at the start")
    report.save("table-1.pdf", "table-1.docx", "table-1.rtf")
    ```

    The companion package `tabreport` lays out the table on pages for PDF, Word and RTF.

    [More about output files](guide/files.md)

## Define the analysis population once

Every table then uses the same subjects and the same treatment groups. A subject with three
headaches is counted once, and a subject without an event still counts in the denominator.

```python
import pandas as pd
import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

safety.counts(
    adae,
    {"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    at_least="12%",
    top_rows={"Any adverse event": "any"},
)
```

The treatment comes from `adsl` and the events from `adae`. To use other columns, other groups or
another subject identifier, see [Change the columns, the groups or the
names](guide/subjects.md#change-the-columns-the-groups-or-the-names).

[Adverse events: all standard tables](guide/events.md)

## Get to know your data first

`ts.describe` shows what each column contains, what is missing and what looks wrong:

```python
ts.describe(adsl[["AGE", "TRTDURD", "SEX"]])
```

[Get to know your data](guide/first-look.md)

## Plot the same results

```python
cancer = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
patients = ts.subject_data(
    cancer, id="USUBJID", by="TRT01P", levels={"TRT01P": ["Chemotherapy", "New drug"]}
)

overall = patients.survival(
    adtte, time={"AVAL": "Months"}, event={"CNSR": 0}, where={"PARAMCD": "OS"}
)
# New drug against Chemotherapy
overall.compare("Chemotherapy").plot().y_axis(label="Alive (%)")
```

[All figures](guide/figures.md)

## Validated against independent sources

Results are compared with SAS output, published papers and R. {{total}} expected values are recorded
with their sources. Where a source gives a different result, the reason is documented.

[How the numbers are validated](guide/proof.md)

## Installation

You type `tabsummary` to install and to import it, and you say "tabular summary". Python 3.11
or later is required, with pandas or Polars. This is a first version, not on PyPI yet, so
[Installation](install.md) shows how to get it from GitHub and how to update it.
