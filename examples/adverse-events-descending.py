"""Adverse events by descending frequency

The preferred term with the most subjects in the total column comes first. This is the default order.
`sort` changes it: alphabetical, by one group, or a separate rule for the classes and the terms, see
[Sort the rows](../guide/events.md#sort-the-rows-by-descending-frequency).
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    levels={"TRT01A": ["Placebo", "Low Dose", "High Dose"]},
)

table = safety.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    top_rows={"Any adverse event": "any"},
    at_least="5%",
    total=True,
)

report = tr.Report(table).title(
    "Table 14.3.1.12",
    "Adverse events by descending frequency",
    "Safety population",
)
report.save(
    "adverse-events-descending.pdf",
    "adverse-events-descending.docx",
    "adverse-events-descending.rtf",
)
