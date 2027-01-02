"""Visits attended

For each planned visit, the subjects who came, who missed it, and whose treatment had already ended.
`row_groups` makes a block for each visit. In each block, 100% is all subjects of the treatment.
"""

import numpy as np
import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# One row for each subject and planned visit
planned = pd.DataFrame(
    {"AVISIT": ["Week 8", "Week 16", "Week 24"], "DAY": [56, 112, 168]}
)
visits = adsl[["USUBJID", "TRTDURD"]].merge(planned, how="cross")
came = adlb[["USUBJID", "AVISIT"]].drop_duplicates()
visits = visits.merge(came, how="left", indicator="CAME")
status = ["Attended", "Did not attend", "Treatment ended before the visit"]
visits["STATUS"] = np.select(
    [visits["CAME"] == "both", visits["TRTDURD"] >= visits["DAY"]],
    status[:2],
    default=status[2],
)
(
    safety.table(
        visits,
        row_groups="AVISIT",
        total=True,
        levels={"STATUS": status},
        labels={"AVISIT": "Visit", "STATUS": "Status"},
    )
    .add_count("STATUS")
    .title("Table 14.1.2.5", "Attendance at each visit", "Safety population")
    .save("visits.pdf", "visits.docx", "visits.rtf", "visits.xlsx")
)
