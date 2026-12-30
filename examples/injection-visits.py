"""Injection site events at each visit

For each monthly injection, the subjects who got it and the highest grade after it. `Overall` takes the
highest grade of all injections. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")  # one row for each injection
events = pd.read_csv("data/inj_events.csv")  # one row for each event
subjects = injections[["USUBJID", "TRT01A"]].drop_duplicates()
safety = ts.subject_data(subjects, id="USUBJID", by="TRT01A", total=True)

worst = events.groupby("INJID")["AETOXGR"].max().rename("GRADE").reset_index()
visits = injections.drop(columns="TRT01A").merge(worst, how="left").fillna({"GRADE": 0})
visits["VISIT"] = "Month " + visits["MONTH"].astype(str)
overall = (
    visits.groupby("USUBJID", as_index=False)["GRADE"].max().assign(VISIT="Overall")
)

table = (
    safety.counts(
        pd.concat([visits, overall]),
        flags={
            "Any event": {"GRADE": ">=1"},
            "Grade 1": {"GRADE": 1},
            "Grade 2": {"GRADE": 2},
            "Grade 3": {"GRADE": 3},
        },
        within="VISIT",
        percent_of="VISIT",
        top_rows={"Subjects with an injection": "n"},
    )
    .headings("column", names=["Visit", "Highest grade"])
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.36",
    "Injection site events by visit and highest grade",
    "Safety population",
)
report.save("injection-visits.pdf", "injection-visits.docx", "injection-visits.rtf")
