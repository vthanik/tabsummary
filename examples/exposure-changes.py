"""Dose delays, missed doses, interruptions and reductions

One table for each kind of change, all in one file: subjects with a change, the number of changes, the
longest delay, and the reasons. 100% is all subjects of the treatment, and in the block of the reasons the
subjects with a change. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adex = pd.read_csv("data/cancer_adex.csv")  # one row for each subject and cycle
reasons = ["Adverse event", "Not compliant", "Scheduling conflict", "Other"]


def table_of(kind, name):
    changes = adex[adex["CHANGE"] == kind]
    # for each subject: how many changes, and the longest delay
    each = changes.groupby("USUBJID", as_index=False).agg(
        TIMES=("CYCLE", "size"), LONGEST=("DELAY", "max")
    )
    people = adsl.merge(each, how="left").fillna({"TIMES": 0})
    safety = ts.subject_data(people, id="USUBJID", by="TRT01P")
    table = (
        safety.table(
            changes,
            total=True,
            levels={"TIMES": {"0": 0, "1": 1, "2 or more": ">=2"}, "REASON": reasons},
            labels={"LONGEST": ""},
        )
        .add_count(label=f"Subjects with a dose {name}")
        .add_count(label=f"Dose {name}s", stats="events")
        .add_part(f"Dose {name}s for each subject", data=people)
        .add_count("TIMES", label="")
    )
    if name == "delay":
        table = table.add_part("Longest delay (days)", data=people).add_summary(
            "LONGEST", stats=["n", "median", "min, max"]
        )
    return table.add_part(
        f"Reason (% of subjects with a dose {name})", data=changes
    ).add_count("REASON", percent_of="with a record", label="")


kinds = {
    "Delayed": "delay",
    "Missed": "omission",
    "Interrupted": "interruption",
    "Reduced": "reduction",
}
tables = [
    table_of(kind, name).title(
        f"Table 14.1.8.{number}", f"Dose {name}s", "Safety population"
    )
    for number, (kind, name) in enumerate(kinds.items(), 3)
]
tr.Report(tables).save(
    "exposure-changes.pdf",
    "exposure-changes.docx",
    "exposure-changes.rtf",
    "exposure-changes.xlsx",
)
