"""Laboratory values by worst grade

A toxicity grade from 0 to 4 describes how far a value is outside the normal range. `per_subject` counts each
patient once, at the worst grade after baseline. 100% is the patients with a value of this test. The last
row combines three grades.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adlbhy,
        row_groups="PARAM",
        where={"PARAMCD": ["ALT", "AST", "BILI"]},
        denominator="with_record",
        per_subject={"ATOXGR": "highest"},
        levels={
            "ATOXGR": {
                "Grade 0": 0,
                "Grade 1": 1,
                "Grade 2": 2,
                "Grade 3": 3,
                "Grade 1 or higher": [1, 2, 3],
            }
        },
        labels={"PARAM": "Test", "ATOXGR": "Worst grade"},
        count_stats="n/N (%)",
    )
    .add_count("ATOXGR")
    .title("Table 14.3.4.3", "Laboratory values by worst grade", "Safety population")
    .save("lab-grade.pdf", "lab-grade.docx", "lab-grade.rtf", "lab-grade.xlsx")
)
