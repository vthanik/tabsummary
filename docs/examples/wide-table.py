"""A table that is too wide for one page

Three treatments with three columns each leave no room for the row labels. `panels=3` prints each treatment
on its own page and repeats the row labels.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {
        "AEBODSYS": "System organ class",
        "AEDECOD": "Preferred term",
        "AESEV": "Severity",
    },
    where={"TRTEMFL": "Y"},
    highest="AESEV",
    across="levels",
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    top_rows={"Any adverse event": "any"},
    at_least="10%",
)

report = (
    tr.Report(table)
    .title(
        "Table 14.3.1.11", "Frequent adverse events by severity", "Safety population"
    )
    .page(
        panels=3,
        continuation="(continued)",
        page_header={"right": "Page {page} of {npages}"},
    )
)
report.save("wide-table.pdf", "wide-table.docx", "wide-table.rtf")
