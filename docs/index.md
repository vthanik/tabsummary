---
title: Tables for articles and clinical trials
---

<div class="hero" markdown>
<div markdown>

# Tables for articles and clinical trials

Give it your data frame. It counts, calculates as SAS does, and gives you the finished
table, with notes that say how each number was made.

<div class="go" markdown>
[Make your first table](start.md){ .md-button .md-button--primary }
[See the examples](examples/index.md){ .md-button }
</div>

</div>
<div markdown>

```{.python .quiet}
import pandas as pd
import tabular_summary as ts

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

## Build a table one step at a time

You start with one line. Each step changes one thing. The new lines are marked.

=== "1. Data"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="5"}
    import pandas as pd
    import tabular_summary as ts

    lung = pd.read_csv("data/lung.csv")
    ts.summary(lung, ["age", "weight_loss"], by="sex")
    ```

    Name the columns to describe, and the column with the groups. The rows and the
    decimals are chosen for you.

    </div>
    <div markdown>

    ```{.python .quiet}
    ts.summary(lung, ["age", "weight_loss"], by="sex")
    ```

    </div>
    </div>

=== "2. Names"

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

    Write your own names. A line in `flags=` counts everybody who meets a condition.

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

=== "3. Cells"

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

    Write a cell the way you want to read it.

    </div>
    <div markdown>

    ```{.python .quiet}
    step = step.stats({"age": "mean (sd)", "weight_loss": "median (q1, q3)"})
    step
    ```

    </div>
    </div>

=== "4. Digits"

    <div class="pair" markdown>
    <div markdown>

    ```{.python .skip hl_lines="4"}
    (
        ts.summary(lung, {...}, by="sex", flags={...})
        .stats({...})
        .precision(sd="data+1", percent=".0%")
    )
    ```

    Say how exact a number prints. `"data+1"` is one decimal more than your data have.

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

    The test follows the cell: a t test for a mean, a rank test for a median, chi-square
    for a percent. The notes name it.

    </div>
    <div markdown>

    ```{.python .quiet}
    step.precision(p=".2f").p_values()
    ```

    </div>
    </div>

=== "6. Files"

    ```{.python .skip hl_lines="3 4 5"}
    import tabular_report as tr

    table = ts.summary(lung, {...}, by="sex", flags={...}).stats({...}).p_values()
    report = tr.Report(table).title("Table 1", "Patients at the start")
    report.save("table-1.pdf", "table-1.docx", "table-1.rtf")
    ```

    The sister package `tabular-report` puts the table on pages: PDF, Word and RTF.

    [All kinds of files](guide/files.md)

## In a trial, say once who the subjects are

Then every table counts the same people, in the same groups. A patient with three
headaches counts once, and a patient without any still belongs to the 100%.

```python
import pandas as pd
import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

safety.counts(
    adae,
    {"AEBODSYS": "Class", "AEDECOD": "Term"},
    where={"TRTEMFL": "Y"},
    at_least="12%",
    top_rows={"Any adverse event": "any"},
)
```

The treatment comes from `adsl`, the events from `adae`. For other columns, other groups or another
name for the patient, see [which word looks in which
table](guide/subjects.md#change-the-columns-the-groups-or-the-names).

[Adverse events, all the usual tables](guide/events.md)

## Draw it from the same numbers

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
overall.compare("Chemotherapy").plot(y_axis={"label": "Alive (%)"})
```

[All figures](guide/figures.md)

## The numbers are checked from outside

Each statistic is compared with printed SAS output, published papers or R. The package
never checks itself: {{total}} expected values were written down first, each with its
source. Where a source disagrees with us, the reason is written down too.

[How we know the numbers are right](guide/proof.md)

## Install it

The package is a first version and not on PyPI yet. This line installs it from GitHub:

```bash
pip install git+https://github.com/vthanik/tabular-summary pandas
```

You need Python 3.11 or newer. It works with pandas and Polars.
