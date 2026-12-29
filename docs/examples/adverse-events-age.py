"""Adverse events by age group

Two columns in `by` give two levels of headings: the treatment, and the age groups below it. Each age
group has its own N, which is the denominator.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    by=["TRT01A", "AGEGR1"],
    where={"TRTEMFL": "Y"},
    levels={"AGEGR1": {"18 to 64": "18-64", "65 or older": ">64"}},
    flags={
        "Any adverse event": {},
        "Related to study drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
        "Severe": {"AESEV": "SEVERE"},
        "Serious": {"AESER": "Y"},
        "Fatal": {"AEOUT": "FATAL"},
    },
)

report = tr.Report(table).title(
    "Table 14.3.1.9", "Adverse events by age group", "Safety population"
)
report.save(
    "adverse-events-age.pdf", "adverse-events-age.docx", "adverse-events-age.rtf"
)
