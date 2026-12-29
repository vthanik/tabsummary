"""Overview of adverse events, all and severe

Each group has two columns: all events, and the severe ones. `across="levels"` puts them beside each
other, and "All" holds every severity.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AESEV": "Severity"},
    where={"TRTEMFL": "Y"},
    highest="AESEV",
    across="levels",
    levels={"AESEV": {"All": ["MILD", "MODERATE", "SEVERE"], "Severe": "SEVERE"}},
    flags={
        "Any adverse event": {},
        "Related to the drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
        "Serious": {"AESER": "Y"},
        "Serious and related": {"AESER": "Y", "AEREL": ["PROBABLE", "POSSIBLE", None]},
        "Died of it": {"AEOUT": "FATAL"},
    },
)

report = tr.Report(table).title(
    "Table 14.3.1.2", "Overview of adverse events by severity", "Safety population"
)
report.save(
    "adverse-events-overview-severe.pdf",
    "adverse-events-overview-severe.docx",
    "adverse-events-overview-severe.rtf",
)
