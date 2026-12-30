"""Liver biopsy and imaging

Only some patients have a biopsy or a scan. One block counts them, and the block below it describes only
these patients. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adliver = pd.read_csv("data/adliver.csv")
arms = ["Low Dose", "High Dose"]
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y", "TRT01A": arms}
)

table = ts.combine(
    {
        "Biopsy": safety.counts(
            adliver,
            flags={"Subjects with a liver biopsy": {"DIAGNOS": ["Normal", "Abnormal"]}},
        ),
        "Of the subjects with a biopsy": safety.summary(
            adliver,
            {"BIOPSY": "Days from the event to the biopsy", "DIAGNOS": "Result"},
            where={"DIAGNOS": "!="},
            levels={"DIAGNOS": ["Normal", "Abnormal"]},
            known=True,
            missing=False,
        ),
        "Imaging": safety.counts(
            adliver,
            flags={
                "Subjects with a scan of the liver": {"SCANRES": ["Normal", "Abnormal"]}
            },
        ),
        "Of the subjects with a scan": safety.summary(
            adliver,
            {"SCAN": "Method", "SCANRES": "Result"},
            where={"SCANRES": "!="},
            levels={
                "SCAN": ["Ultrasound", "MRI", "Other"],
                "SCANRES": ["Normal", "Abnormal"],
            },
            known=True,
            missing=False,
        ),
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.4.21", "Liver biopsy and imaging", "Safety population"
)
report.save("liver-biopsy.pdf", "liver-biopsy.docx", "liver-biopsy.rtf")
