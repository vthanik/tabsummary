"""Visits attended

For each planned visit, the subjects who came, who missed it, and whose treatment had already ended.
`within` makes a block for each visit.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

# One row for each subject and planned visit.
planned = pd.DataFrame(
    {"AVISIT": ["Week 8", "Week 16", "Week 24"], "DAY": [56, 112, 168]}
)
visits = adsl[["USUBJID", "TRTDURD"]].merge(planned, how="cross")
came = adlb[["USUBJID", "AVISIT"]].drop_duplicates()
visits = visits.merge(came, how="left", indicator="CAME")
visits["STATUS"] = "Did not attend"
visits.loc[~(visits["TRTDURD"] >= visits["DAY"]), "STATUS"] = (
    "Treatment ended before the visit"
)
visits.loc[visits["CAME"] == "both", "STATUS"] = "Attended"

table = safety.counts(
    visits,
    {"STATUS": "Status"},
    within="AVISIT",
    levels={
        "AVISIT": ["Week 8", "Week 16", "Week 24"],
        "STATUS": ["Attended", "Did not attend", "Treatment ended before the visit"],
    },
).blank_lines()

report = tr.Report(table).title(
    "Table 14.1.2.5", "Attendance at each visit", "Safety population"
)
report.save("visits.pdf", "visits.docx", "visits.rtf")
