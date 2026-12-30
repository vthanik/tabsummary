"""Intercurrent events up to each visit

One page for each visit: the subjects with an event so far, and the state of every subject on the day of the
visit. A loop makes the reports, and `tr.save` puts them into one file. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adice = pd.read_csv(
    "data/adice.csv"
)  # one row for each subject and state, with its days
randomized = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"RANDFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
)
kinds = ["Treatment stopped", "Rescue medication", "Death"]
states = ["No intercurrent event", *kinds]

reports = []
for visit, day in {"Week 8": 56, "Week 16": 112, "Week 24": 168}.items():
    so_far = adice[(adice["SEQN"] > 0) & (adice["ASTDY"] <= day)]
    today = adice[adice["ASTDY"].le(day) & adice["AENDY"].ge(day)]
    table = ts.combine(
        {
            f"Event up to {visit.lower()}": randomized.counts(
                so_far,
                {"STATE": "Event"},
                levels={"STATE": kinds},
                top_rows={"Any event": "any"},
            ),
            f"State at {visit.lower()}": randomized.counts(
                today, {"STATE": "State"}, levels={"STATE": states}
            ),
        }
    ).blank_lines()
    reports.append(
        tr.Report(table).title(
            "Table 14.2.7.2",
            "Intercurrent events",
            "All randomized patients",
            f"Visit: {visit}",
        )
    )

tr.save(
    reports,
    "intercurrent-events-visits.pdf",
    "intercurrent-events-visits.docx",
    "intercurrent-events-visits.rtf",
)
