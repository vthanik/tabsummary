"""Adverse events: patients and events

Each cell shows the number of patients, their percentage, and the number of events in square brackets.
With the high dose, 25 patients had 36 events of pruritus. A patient counts once in each row, and 100%
is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        where={"TRTEMFL": "Y"},
        labels={"AEDECOD": "Preferred term"},
        count_stats="n (%) [events]",
    )
    .add_count(rows="Any adverse event")
    .add_count("AEDECOD", at_least="8%", sort=ts.FREQUENCY)
    .title("Table 14.3.1.3", "Adverse events: patients and events", "Safety population")
    .save(
        "adverse-events-subjects-events.pdf",
        "adverse-events-subjects-events.docx",
        "adverse-events-subjects-events.rtf",
        "adverse-events-subjects-events.xlsx",
    )
)
