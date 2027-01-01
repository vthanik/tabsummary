"""Intercurrent events

Events after the start of treatment that change what the endpoint means: the subjects with each event, the
order of the events, and the time in each state. 100% is all subjects of the treatment. The last part adds up
the patient-years with the statistic `sum`. The data are simulated.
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
states = ["No intercurrent event", *kinds]
events = adice[adice["SEQN"] > 0]
# one row for each subject, with the first and the second event
order = events.pivot(index="USUBJID", columns="SEQN", values="STATE").reset_index()
order.columns = ["USUBJID", "FIRST", "SECOND"]
order["SECOND"] = order["SECOND"].fillna("No other event")
adice["YEARS"] = (adice["AENDY"] - adice["ASTDY"] + 1) / 365.25
adice["EVENT"] = adice["STATE"]
(
    randomized.table(
        adice,
        levels={
            "EVENT": kinds,
            "FIRST": kinds,
            "STATE": {"All states": states, **{state: state for state in states}},
        },
        labels={"YEARS": ""},
    )
    .add_part("Subjects with an intercurrent event", where={"SEQN": ">0"})
    .add_count(label="Any event")
    .add_count("EVENT", label="")
    .add_part("First event, and the event after it", data=order)
    .add_count("SECOND", inside="FIRST", sort="frequency", label="")
    .add_part(
        "Patient-years in each state",
        data=adice,
        sections="STATE",
        per_subject={"YEARS": "each"},
    )
    .add_summary("YEARS", stats={"": "{sum:.1f}"})
    .title(
        "Table 14.2.7.1", "Intercurrent events up to week 24", "All randomized patients"
    )
    .save(
        "intercurrent-events.pdf",
        "intercurrent-events.docx",
        "intercurrent-events.rtf",
        "intercurrent-events.xlsx",
    )
)
