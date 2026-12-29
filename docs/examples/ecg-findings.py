"""ECG findings by visit

A doctor assesses each ECG as normal or abnormal. The table shows this finding and its change from
baseline at each visit. `known=True` adds the row `n`, the number of subjects with an ECG at that visit,
which is also the denominator of the percentages. The data are simulated.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adegint = pd.read_csv("data/adegint.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.over_time(
    adegint,
    {"AVALC": "Finding", "CHGCAT": "Change from baseline"},
    time="AVISIT",
    levels={
        "AVISIT": ["Baseline", "Week 24", "Worst on treatment"],
        "AVALC": [
            "Normal",
            "Abnormal, not clinically significant",
            "Abnormal, clinically significant",
        ],
        "CHGCAT": ["Worse", "No change", "Better"],
    },
    known=True,
    missing=False,
).blank_lines()

report = (
    tr.Report(table)
    .title("Table 14.3.5.6", "ECG findings by visit", "Safety population")
    .footnote("Worst on treatment = the most severe finding after baseline.")
    .page(font_size=8)
)
report.save("ecg-findings.pdf", "ecg-findings.docx", "ecg-findings.rtf")
