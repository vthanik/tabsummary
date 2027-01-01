"""ECG: categories of the increase, treatments below each other

The classes of the increase stand in columns, and each visit has one row for each treatment. N is the number
of subjects with a change from baseline at this visit, which is 100% of the row. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adeg,
        columns="CHG",
        sections="AVISIT",
        where={"AVISITN": ">1", "CHG": "not missing"},
        percent_of="TRT01A",
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "AVISIT": "AVISITN",
            "CHG": {
                "30 ms or less": "<=30",
                "More than 30 to 60 ms": ">30, <=60",
                "More than 60 ms": ">60",
            },
        },
        labels={"TRT01A": "Treatment", "AVISIT": "Visit", "CHG": "Increase in QTcF"},
    )
    .add_count("TRT01A")
    .section_headings("column")
    .column_headings(n=False)
    .add_footnote(
        "QTcF = QT interval corrected for heart rate by Fridericia's formula."
    )
    .title("Table 14.3.5.8", "Increase in QTcF from baseline", "Safety population")
    .save(
        "ecg-increase-rows.pdf",
        "ecg-increase-rows.docx",
        "ecg-increase-rows.rtf",
        "ecg-increase-rows.xlsx",
    )
)
