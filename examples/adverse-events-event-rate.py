"""Adverse event rate per 100 patient-years, all events

For each treatment: the number of events, the time on treatment in patient-years, and the events per 100
patient-years. `count="events"` counts every event, also repeated events of the same patient. `at_least`
looks at the patients with the event, not at the rate.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y", "TRTDURD": ">0"},
    labels={"TRTDURD": "time on treatment"},
)
(
    safety.table(
        adae,
        columns=["TRT01A", "statistics"],
        where={"TRTEMFL": "Y"},
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_rate(
        "AEDECOD",
        inside="AEBODSYS",
        count="events",
        time="TRTDURD",
        time_unit="days",
        per="100 years",
        stats=["events", "years", "{rate:.1f}"],
        at_least="12%",
        sort="frequency",
    )
    .title(
        "Table 14.3.1.11",
        "All adverse events per 100 patient-years",
        "Treated patients with a known time on treatment",
    )
    .save(
        "adverse-events-event-rate.pdf",
        "adverse-events-event-rate.docx",
        "adverse-events-event-rate.rtf",
        "adverse-events-event-rate.xlsx",
    )
)
