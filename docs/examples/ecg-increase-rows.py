"""ECG: categories of the increase, treatments below each other

The categories stand in columns, and each visit has one row for each treatment. The first column shows the
number of patients with a change from baseline at this visit, which is 100% of the row. The data are
simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adeg = pd.read_csv("data/adeg.csv").merge(adsl[["USUBJID", "TRT01A"]])
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

table = (
    everybody.crosstab(
        adeg,
        rows={"TRT01A": "Treatment"},
        columns={"CHG": "Increase in QTcF, n (%)"},
        within={"AVISIT": "Visit"},
        where={"AVISITN": ">1", "CHG": "!="},
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "CHG": {
                "30 ms or less": "<=30",
                "More than 30 to 60 ms": ">30, <=60",
                "More than 60 ms": ">60",
            },
        },
        percent_of="row",
        total={"first column": "n"},
    )
    .headings("column")
    .blank_lines()
)

report = (
    tr.Report(table)
    .title("Table 14.3.5.8", "Increase in QTcF from baseline", "Safety population")
    .footnote("QTcF = QT interval corrected for heart rate by Fridericia's formula.")
)
report.save("ecg-increase-rows.pdf", "ecg-increase-rows.docx", "ecg-increase-rows.rtf")
