"""Laboratory values by worst grade

A grade says how far a value is from normal, from 0 to 4. `highest=` counts each patient once, at the
worst grade after the start. The last line joins three grades.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adlbhy,
    {"ATOXGR": "Worst grade"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "AST", "BILI"]},
    highest="ATOXGR",
    percent_of="PARAM",
    levels={
        "ATOXGR": {
            "Grade 0": 0,
            "Grade 1": 1,
            "Grade 2": 2,
            "Grade 3": 3,
            "Grade 1 or higher": [1, 2, 3],
        }
    },
    labels={"PARAM": "test", "ATOXGR": "grade"},
)

report = tr.Report(table).title(
    "Table 14.3.4.3", "Laboratory values by worst grade", "Safety population"
)
report.save("lab-grade.pdf", "lab-grade.docx", "lab-grade.rtf")
