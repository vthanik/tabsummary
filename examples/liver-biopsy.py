"""Liver biopsy and imaging

Only some patients have a biopsy or a scan. One block counts them, and 100% is all patients of the treatment.
The block below it describes only these patients, and they are 100%. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adliver = pd.read_csv("data/adliver.csv")
arms = ["Low Dose", "High Dose"]
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y", "TRT01A": arms}
)
result = ["Normal", "Abnormal"]
(
    safety.table(
        adliver,
        percent_of="non-missing",
        levels={
            "DIAGNOS": result,
            "SCANRES": result,
            "SCAN": ["Ultrasound", "MRI", "Other"],
        },
        labels={
            "BIOPSY": "Days from the event to the biopsy",
            "DIAGNOS": "Result",
            "SCAN": "Method",
            "SCANRES": "Result",
        },
    )
    .add_part("Biopsy")
    .add_count(
        label="Subjects with a liver biopsy",
        where={"DIAGNOS": "not missing"},
        percent_of="N",
    )
    .add_part("Of the subjects with a biopsy", where={"DIAGNOS": "not missing"})
    .add_summary("BIOPSY")
    .add_count("DIAGNOS")
    .add_part("Imaging")
    .add_count(
        label="Subjects with a scan of the liver",
        where={"SCANRES": "not missing"},
        percent_of="N",
    )
    .add_part("Of the subjects with a scan", where={"SCANRES": "not missing"})
    .add_count("SCAN", "SCANRES")
    .title("Table 14.3.4.21", "Liver biopsy and imaging", "Safety population")
    .save(
        "liver-biopsy.pdf", "liver-biopsy.docx", "liver-biopsy.rtf", "liver-biopsy.xlsx"
    )
)
