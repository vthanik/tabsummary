"""Adverse events by sex

`within="SEX"` creates a section for women and a section for men. The first row of each section shows its
N, which is the denominator of the percentages below it.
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
    levels={"SEX": {"Women": "F", "Men": "M"}},
)

table = safety.counts(
    adae,
    {"AEDECOD": "Preferred term"},
    where={"TRTEMFL": "Y"},
    within="SEX",
    top_rows={"Any adverse event": "any"},
    at_least="15%",
)

report = tr.Report(table).title(
    "Table 14.3.1.10", "Adverse events by sex", "Safety population"
)
report.save(
    "adverse-events-sex.pdf", "adverse-events-sex.docx", "adverse-events-sex.rtf"
)
