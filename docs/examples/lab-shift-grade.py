"""Laboratory shift from baseline to the worst grade

Each line starts at one baseline grade. N is the number of patients with this grade at baseline, and
100% of the line. The columns show the worst grade after baseline. Each treatment has its own page.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbgr = pd.read_csv("data/adlbgr.csv")

panels = {
    "WBC": "Hematology",
    "LYMPH": "Hematology",
    "PLAT": "Hematology",
    "ALT": "Liver function",
    "AST": "Liver function",
    "BILI": "Liver function",
}
adlbgr["PANEL"] = adlbgr["PARAMCD"].map(panels)
grades = {"Grade 0": 0, "Grade 1": 1, "Grade 2": 2, "Grade 3": 3}

reports = []
for arm in ["Placebo", "Low Dose", "High Dose"]:
    safety = ts.subject_data(
        adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y", "TRT01A": arm}
    )
    table = safety.crosstab(
        adlbgr,
        rows={"BTOXGR": "Baseline grade"},
        columns={"ATOXGR": "Worst grade after baseline, n (%)"},
        within=["PANEL", "PARAM"],
        where={"PARAMCD": list(panels)},
        levels={"BTOXGR": grades, "ATOXGR": grades},
        percent_of="BTOXGR",
        total={"first column": "N"},
    ).blank_lines(after="PARAM")
    reports.append(
        tr.Report(table)
        .title(
            "Table 14.3.4.6",
            "Laboratory shift from baseline to the worst grade",
            "Safety population",
        )
        .page(orientation="portrait", page_header={"right": "Page {page} of {npages}"})
    )

tr.save(reports, "lab-shift-grade.pdf", "lab-shift-grade.docx", "lab-shift-grade.rtf")
