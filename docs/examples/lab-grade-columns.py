"""Worst laboratory grade with one column for each grade

One page for each treatment. N is the number of patients with a value of this test after baseline,
and 100% of the row. Each patient is counted once for each test, at the worst grade.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbgr = pd.read_csv("data/adlbgr.csv")
safety = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

groups = {
    "Hematology": ["LYMPH", "PLAT", "WBC"],
    "Liver function": ["ALKPH", "ALT", "AST", "BILI", "GGT"],
    "Metabolism": ["CA", "SODIUM"],
}
group_of = {test: name for name, tests in groups.items() for test in tests}
adlbgr["LBCAT"] = adlbgr["PARAMCD"].map(group_of)

reports = []
for treatment, subjects in safety.split_by("TRT01A").items():
    table = subjects.counts(
        adlbgr,
        {"PARAM": "Laboratory test", "ATOXGR": "Worst grade"},
        within="LBCAT",
        highest="ATOXGR",
        across="levels",
        levels={"ATOXGR": {f"Grade {grade}": grade for grade in range(5)}},
        percent_of="PARAM",
        total={"first column": "N"},
        sort="alphabet",
    ).blank_lines()
    report = (
        tr.Report(table)
        .title(
            "Table 14.3.4.8",
            "Worst laboratory grade after baseline",
            "Safety population",
            f"Treatment: {treatment} (N = {subjects.n})",
        )
        .footnote("N = patients with a value of this test after baseline.")
    )
    reports.append(report)

tr.save(
    reports,
    "lab-grade-columns.pdf",
    "lab-grade-columns.docx",
    "lab-grade-columns.rtf",
)
