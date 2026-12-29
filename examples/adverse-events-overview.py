"""Overview of adverse events

Each row is one condition. Events with a missing relationship count as related, which is the conservative
choice.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    where={"TRTEMFL": "Y"},
    flags={
        "Any adverse event": {},
        "Related to study drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
        "Severe": {"AESEV": "SEVERE"},
        "Serious": {"AESER": "Y"},
        "Fatal": {"AEOUT": "FATAL"},
    },
)

report = tr.Report(table).title(
    "Table 14.3.1.1", "Overview of adverse events", "Safety population"
)
report.save(
    "adverse-events-overview.pdf",
    "adverse-events-overview.docx",
    "adverse-events-overview.rtf",
)
