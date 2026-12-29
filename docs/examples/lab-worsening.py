"""Laboratory grades worse than at baseline

N is the number of patients with a result for this test, and it is the denominator of the rows below it. A
patient is counted at the worst grade, and only if it is higher than at baseline.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbgr = pd.read_csv("data/adlbgr.csv")
adlbgr["WORSE"] = adlbgr["ATOXGR"].where(adlbgr["ATOXGR"] > adlbgr["BTOXGR"], 0)

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adlbgr,
    {"WORSE": "Worst grade"},
    highest="WORSE",
    within="PARAM",
    percent_of="PARAM",
    top_rows={"N": "n"},
    levels={
        "PARAM": [*adlbgr["PARAM"].unique()],
        "WORSE": {"Any grade": ">=1", "Grade 1": 1, "Grade 2": 2, "Grade 3-4": [3, 4]},
    },
    labels={"PARAM": "test"},
)

report = (
    tr.Report(table)
    .title(
        "Table 14.3.4.4",
        "Laboratory grades worse than at baseline",
        "Safety population",
    )
    .page(font_size=8)
)
report.save("lab-worsening.pdf", "lab-worsening.docx", "lab-worsening.rtf")
