"""Laboratory grade at each visit by baseline grade

Treatment, test, visit and baseline grade stand in columns at the left, and the grade at the visit at the
right. The denominator of each row is the number of patients with this baseline grade at this visit.

The grades are derived from the value and the upper limit of normal (ULN), with the limits of the CTCAE for
patients with a normal baseline.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")

times_uln = {"ALT": [1, 3, 5, 20], "BILI": [1, 1.5, 3, 10]}
for test, limits in times_uln.items():
    rows = adlb["PARAMCD"] == test
    for value, grade in {"AVAL": "GRADE", "BASE": "START"}.items():
        ratio = adlb.loc[rows, value] / adlb.loc[rows, "ANRHI"]
        adlb.loc[rows, grade] = pd.cut(ratio, [-1, *limits, 1e9], labels=range(5))
adlb = adlb.merge(adsl[["USUBJID", "TRT01A"]], on="USUBJID")

everybody = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})
grades = {f"Grade {i}": i for i in range(5)}
table = (
    everybody.crosstab(
        adlb,
        rows={"START": "Baseline grade"},
        columns={"GRADE": "Grade at the visit, n (%)"},
        within={"TRT01A": "Treatment", "PARAMCD": "Test", "AVISIT": "Visit"},
        where={"PARAMCD": list(times_uln), "AVISITN": ">1"},
        levels={
            "START": {"Grade 0": 0, "Grade 1": 1, "Grade 2": 2},
            "GRADE": grades,
            "TRT01A": ["Placebo", "Low Dose", "High Dose"],
        },
        percent_of="START",
        total={"first column": "N", "last row": "Any grade"},
    )
    .headings("column")
    .blank_lines(3)
)

report = (
    tr.Report(table)
    .title("Table 14.3.4.7", "Liver function: grade at each visit", "Safety population")
    .footnote("ALT = alanine aminotransferase. BILI = total bilirubin.")
    .page(font_size=8)
)
report.save("lab-grade-visit.pdf", "lab-grade-visit.docx", "lab-grade-visit.rtf")
