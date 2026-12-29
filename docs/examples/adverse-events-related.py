"""Adverse events by relationship to the drug

`across="levels"` puts "not related" and "related" beside each other in each group.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEDECOD": "Term", "AEREL": "Related"},
    where={"TRTEMFL": "Y"},
    highest="AEREL",
    across="levels",
    at_least="10%",
    levels={
        "AEREL": {
            "Not related": ["NONE", "REMOTE"],
            "Related": ["POSSIBLE", "PROBABLE", None],
        }
    },
)

report = tr.Report(table).title(
    "Table 14.3.1.5", "Adverse events by relationship to the drug", "Safety population"
)
report.save(
    "adverse-events-related.pdf",
    "adverse-events-related.docx",
    "adverse-events-related.rtf",
)
