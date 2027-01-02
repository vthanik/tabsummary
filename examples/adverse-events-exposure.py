"""Exposure-adjusted incidence of adverse events

Patients on placebo were treated for longer, so they had more time to develop an adverse event. The
exposure-adjusted incidence rate accounts for this: the patients with the event, divided by the time at
risk of all patients, here per 100 patient-years. `until` ends the time of a patient at the first event
of the row.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRTDURD": "time on treatment"},
)
(
    safety.table(
        adae,
        columns="TRT01A",
        stats_in_columns=True,
        where={"TRTEMFL": "Y"},
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_rate(
        "AEDECOD",
        inside="AEBODSYS",
        rows="Any adverse event",
        count="subjects",
        time="TRTDURD",
        time_unit="days",
        until="ASTDY",
        per="100 years",
        stats=["n", "{rate:.1f}"],
        at_least="12%",
        sort="frequency",
    )
    .title(
        "Table 14.3.1.8", "Adverse events per 100 patient-years", "Safety population"
    )
    .save(
        "adverse-events-exposure.pdf",
        "adverse-events-exposure.docx",
        "adverse-events-exposure.rtf",
        "adverse-events-exposure.xlsx",
    )
)
