"""Adverse events by grade group

Three columns for each group: any grade, grade 3-4 and grade 5. `levels=` names the columns and
says which grades belong to each. A grade may stand in several columns.

The study recorded the severity and not the grade. The example makes grades of it: mild is 1,
moderate is 2, severe is 3, and an event that ended in death is 5.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")

grades = adae["AESEV"].map({"MILD": 1, "MODERATE": 2, "SEVERE": 3})
adae["GRADE"] = grades.mask(adae["AEOUT"] == "FATAL", 5)

safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae,
    {"AEBODSYS": "System Organ Class", "AEDECOD": "Preferred Term", "GRADE": "Grade"},
    where={"TRTEMFL": "Y"},
    highest="GRADE",
    across="levels",
    levels={
        "GRADE": {
            "Any grade": [1, 2, 3, 4, 5],
            "Grade 3-4": [3, 4],
            "Grade 5": 5,
        }
    },
    top_rows={"Total subjects with an event": "any"},
    at_least="10%",
).blank_lines()

report = (
    tr.Report(table)
    .title("Table 14.3.1.4", "Adverse events by grade group", "Safety population")
    .style(width=0.75)
    .style(columns="label", width=2.2)
    .page(font_size=7)
)
report.save(
    "adverse-events-grade.pdf",
    "adverse-events-grade.docx",
    "adverse-events-grade.rtf",
)
