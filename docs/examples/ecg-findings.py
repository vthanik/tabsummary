"""ECG findings by visit

A doctor assesses each ECG as normal or abnormal. The table shows this finding and its change from baseline
at each visit. 100% is the subjects with an ECG at the visit, or with a change from baseline. The data are
simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adegint = pd.read_csv("data/adegint.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
visits = ["Baseline", "Week 24", "Worst on treatment"]
(
    safety.table(
        adegint,
        row_groups="AVISIT",
        where={"AVISIT": visits},
        denominator="with_value",
        levels={
            "AVISIT": visits,
            "AVALC": [
                "Normal",
                "Abnormal, not clinically significant",
                "Abnormal, clinically significant",
            ],
            "CHGCAT": ["Worse", "No change", "Better"],
        },
        labels={
            "AVISIT": "Visit",
            "AVALC": "Finding",
            "CHGCAT": "Change from baseline",
        },
        count_stats="n/N (%)",
    )
    .add_count("AVALC", "CHGCAT")
    .add_footnote("Worst on treatment = the most severe finding after baseline.")
    .title("Table 14.3.5.6", "ECG findings by visit", "Safety population")
    .save(
        "ecg-findings.pdf", "ecg-findings.docx", "ecg-findings.rtf", "ecg-findings.xlsx"
    )
)
