"""Vital signs: categories of the change, treatments below each other

One table for the change in blood pressure at each visit. `within=` takes two columns: the measurement and
the visit.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
advs = pd.read_csv("data/advs.csv").merge(adsl[["USUBJID", "TRT01A"]])
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

table = (
    everybody.crosstab(
        advs,
        rows={"TRT01A": "Treatment"},
        columns={"CHG": "Change from baseline (mmHg), n (%)"},
        within={"PARAM": "Measurement", "AVISIT": "Visit"},
        where={"PARAMCD": ["SYSBP", "DIABP"], "AVISITN": ">1", "CHG": "!="},
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "PARAM": {
                "Systolic blood pressure": "Systolic Blood Pressure (mmHg)",
                "Diastolic blood pressure": "Diastolic Blood Pressure (mmHg)",
            },
            "CHG": {
                "Decrease of 20 or more": "<=-20",
                "Less than 20 up or down": ">-20, <20",
                "Increase of 20 or more": ">=20",
            },
        },
        percent_of="row",
        total={"first column": "n"},
    )
    .headings("column")
    .blank_lines(after="AVISIT")
)

report = tr.Report(table).title(
    "Table 14.3.6.6", "Change in blood pressure by category", "Safety population"
)
report.save("vital-change-rows.pdf", "vital-change-rows.docx", "vital-change-rows.rtf")
