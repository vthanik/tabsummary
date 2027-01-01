"""Intercurrent events up to each visit

One page for each visit: the subjects with an event so far, and the state of every subject on the day of the
visit. 100% is all subjects of the treatment. `pages` makes the pages, and the second part has its own
`data`. The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
# one row for each subject and state, with its days
adice = pd.read_csv("data/adice.csv")
arms = ["Placebo", "Low Dose", "High Dose"]
randomized = ts.subject_data(
    adsl, id="USUBJID", by="TRT01P", where={"RANDFL": "Y"}, levels={"TRT01P": arms}
)
kinds = ["Treatment stopped", "Rescue medication", "Death"]
visits = {"Week 8": 56, "Week 16": 112, "Week 24": 168}
events = adice[adice["SEQN"] > 0].rename(columns={"STATE": "EVENT"})
# all events that began up to the day of the visit
so_far = pd.concat(
    [
        events[events["ASTDY"] <= day].assign(VISIT=visit)
        for visit, day in visits.items()
    ]
)
# the state on the day of the visit
today = pd.concat(
    [
        adice[adice["ASTDY"].le(day) & adice["AENDY"].ge(day)].assign(VISIT=visit)
        for visit, day in visits.items()
    ]
)
(
    randomized.table(
        so_far,
        pages="VISIT",
        levels={
            "VISIT": [*visits],
            "EVENT": kinds,
            "STATE": ["No intercurrent event", *kinds],
        },
        labels={"VISIT": "Visit"},
    )
    .add_part("Event up to the visit")
    .add_count(label="Any event")
    .add_count("EVENT", label="")
    .add_part("State at the visit", data=today)
    .add_count("STATE", label="")
    .title("Table 14.2.7.2", "Intercurrent events", "All randomized patients")
    .save(
        "intercurrent-events-visits.pdf",
        "intercurrent-events-visits.docx",
        "intercurrent-events-visits.rtf",
        "intercurrent-events-visits.xlsx",
    )
)
