"""Adverse events by class, term and maximum severity

Three levels of rows: class, preferred term and severity. The severity rows stand below each term, and also
below each class and below the first row. Each patient is counted once in each of these blocks, at the maximum
severity in it.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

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
    levels={"AESEV": {"Mild": "MILD", "Moderate": "MODERATE", "Severe": "SEVERE"}},
    top_rows={"Any adverse event": "any"},
    at_least="12%",
).blank_lines(after="AEDECOD")

report = tr.Report(table).title(
    "Table 14.3.1.5",
    "Adverse events by class, term and maximum severity",
    "Safety population",
)
report.save(
    "adverse-events-severity-class.pdf",
    "adverse-events-severity-class.docx",
    "adverse-events-severity-class.rtf",
)
