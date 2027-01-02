"""Laboratory grades worse than at baseline

A patient is counted at the worst grade after baseline, and only if it is higher than at baseline. 100% is
the patients with a result for this test.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbgr = pd.read_csv("data/adlbgr.csv")
# 0 if the grade is not higher than at baseline
adlbgr["WORSE"] = adlbgr["ATOXGR"].where(adlbgr["ATOXGR"] > adlbgr["BTOXGR"], 0)
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adlbgr,
        row_groups="PARAM",
        denominator="with_record",
        per_subject={"WORSE": "highest"},
        labels={"PARAM": "Test"},
        count_stats="n/N (%)",
    )
    .add_count(
        rows={
            "Any grade": {"WORSE": ">=1"},
            "Grade 1": {"WORSE": 1},
            "Grade 2": {"WORSE": 2},
            "Grade 3-4": {"WORSE": ">=3"},
        }
    )
    .title(
        "Table 14.3.4.4",
        "Laboratory grades worse than at baseline",
        "Safety population",
    )
    .save(
        "lab-worsening.pdf",
        "lab-worsening.docx",
        "lab-worsening.rtf",
        "lab-worsening.xlsx",
    )
)
