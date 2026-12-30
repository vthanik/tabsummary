"""Dose delays, missed doses, interruptions and reductions

One table for each kind of change: subjects with any change, how many changes they had, the longest delay,
and the reasons. In the block of the reasons, 100% is the subjects with a change. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adex = pd.read_csv("data/cancer_adex.csv")  # one row for each subject and cycle
reasons = ["Adverse event", "Not compliant", "Scheduling conflict", "Other"]


def table_of(kind, name):
    changes = adex[adex["CHANGE"] == kind]
    people = adsl.merge(
        changes.groupby("USUBJID", as_index=False).agg(
            TIMES=("CYCLE", "size"), LONGEST=("DELAY", "max")
        ),
        how="left",
    ).fillna({"TIMES": 0})
    safety = ts.subject_data(people, id="USUBJID", by="TRT01P", total=True)
    blocks = {
        "": safety.counts(changes, flags={"": {}}).stats(
            categories=[
                f"Subjects with a dose {name}: n (%)",
                f"Number of dose {name}s: events",
            ]
        ),
        f"Dose {name}s for each subject": safety.counts(
            people,
            {"TIMES": "Times"},
            levels={"TIMES": {"0": 0, "1": 1, "2 or more": ">=2"}},
        ),
    }
    if name == "delay":
        blocks["Longest delay (days)"] = safety.summary(
            {"LONGEST": ""}, missing=False
        ).stats(["n", "median", "min, max"])
    blocks[f"Reason (% of subjects with a dose {name})"] = safety.counts(
        changes,
        {"REASON": "Reason"},
        levels={"REASON": reasons},
        percent_of="any event",
    )
    note = "Percentages are based on subjects with at least one record in the data."
    return ts.combine(blocks).texts({note: ""}).blank_lines()


kinds = {
    "Delayed": "delay",
    "Missed": "omission",
    "Interrupted": "interruption",
    "Reduced": "reduction",
}
reports = [
    tr.Report(table_of(kind, name)).title(
        f"Table 14.1.8.{number}", f"Dose {name}s", "Safety population"
    )
    for number, (kind, name) in enumerate(kinds.items(), 3)
]
tr.save(
    reports, "exposure-changes.pdf", "exposure-changes.docx", "exposure-changes.rtf"
)
