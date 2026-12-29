"""Adverse events by system organ class and preferred term

The most frequent stand first. `at_least="5%"` keeps the lines where one group reaches 5%.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEBODSYS": "Class", "AEDECOD": "Term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="5%",
)

report = tr.Report(table).title(
    "Table 14.3.1.2",
    "Adverse events in 5% of the patients or more",
    "Safety population",
)
report.save(
    "adverse-events-class-term.pdf",
    "adverse-events-class-term.docx",
    "adverse-events-class-term.rtf",
)
