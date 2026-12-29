"""ECG: categories of the value and of the increase

Each visit has two blocks: the category of the QTcF value, and the category of the increase from baseline.
The last row of the second block counts all increases of more than 30 ms again. A value can be part of
several rows, if `levels` lists it more than once. The data are simulated.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

adeg["VALUE"] = adeg["AVAL"]
adeg["INCREASE"] = adeg["CHG"]

table = (
    safety.over_time(
        adeg,
        {"VALUE": "Value", "INCREASE": "Increase from baseline"},
        time="AVISIT",
        within={"PARAM": "Test"},
        levels={
            "VALUE": {
                "450 ms or less": "<=450",
                "More than 450 to 480 ms": ">450, <=480",
                "More than 480 to 500 ms": ">480, <=500",
                "More than 500 ms": ">500",
            },
            "INCREASE": {
                "30 ms or less": "<=30",
                "More than 30 to 60 ms": ">30, <=60",
                "More than 60 ms": ">60",
                "Any increase of more than 30 ms": ">30",
            },
        },
        known=True,
        missing=False,
    )
    .headings("column", names=["Test", "Visit", "Measure", "Category"])
    .blank_lines(2)
)

report = (
    tr.Report(table)
    .title("Table 14.3.5.7", "Categories of the QTc interval", "Safety population")
    .footnote("QTcF = QT interval corrected for heart rate by Fridericia's formula.")
    .page(font_size=8)
)
report.save("ecg-categories.pdf", "ecg-categories.docx", "ecg-categories.rtf")
