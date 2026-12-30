"""Laboratory: increase of the grade

How many patients have a worse grade than at baseline? One patient can be in several columns: an increase to
grade 3 is also an increase to grade 2 or higher, and any increase.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbgr = pd.read_csv("data/adlbgr.csv").merge(adsl[["USUBJID", "TRT01A"]])
everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

known = adlbgr.dropna(subset=["BTOXGR", "ATOXGR"]).copy()
known["INCREASE"] = known["ATOXGR"].where(known["ATOXGR"] > known["BTOXGR"], 0)

table = (
    everybody.crosstab(
        known,
        rows={"TRT01A": "Treatment"},
        columns={"INCREASE": "Increase of the grade, n (%)"},
        within={"PARAM": "Test"},
        where={"PARAMCD": ["WBC", "LYMPH", "PLAT", "ALT", "AST", "BILI"]},
        levels={
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
            "INCREASE": {
                "No increase": 0,
                "Any increase": ">0",
                "To grade 2 or higher": ">=2",
                "To grade 3 or higher": ">=3",
            },
        },
        percent_of="row",
        total={"first column": "n"},
    )
    .headings("column")
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.4.11", "Laboratory: increase of the grade", "Safety population"
)
report.save(
    "lab-grade-increase.pdf", "lab-grade-increase.docx", "lab-grade-increase.rtf"
)
