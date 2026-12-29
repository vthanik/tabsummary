"""Adverse events compared with placebo

Risk differences in percentage points with 95% confidence intervals, and Fisher's exact test. With many
rows there are many tests, so a single small p-value is weak evidence.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = (
    safety.counts(
        adae,
        {"AEDECOD": "Preferred term"},
        where={"TRTEMFL": "Y"},
        at_least="10%",
    )
    .compare("Placebo", groups=["High Dose"])
    .p_values("fisher")
)

report = tr.Report(table).title(
    "Table 14.3.1.6",
    "Adverse events, high dose compared with placebo",
    "Safety population",
)
report.save(
    "adverse-events-difference.pdf",
    "adverse-events-difference.docx",
    "adverse-events-difference.rtf",
)
