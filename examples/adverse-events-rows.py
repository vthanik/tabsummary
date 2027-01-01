"""Adverse events: subjects and events in separate rows

Two rows below each preferred term: the number of subjects with the event, and the number of events. The
class and the term are `sections`, so they are headings without numbers. The limit is 15 patients in all
treatments together. "Any of these events" counts only the events of these terms, and `at_least` chooses
only the rows of its own step, so pandas chooses the terms first. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# Terms that at least 15 patients had, over all treatments
shown = adae[(adae["TRTEMFL"] == "Y") & (adae["AESER"] == "N")]
subjects = shown.groupby("AEDECOD")["USUBJID"].nunique()
frequent = shown[shown["AEDECOD"].map(subjects) >= 15]
(
    safety.table(frequent)
    .add_part("Any of these events")
    .add_count(label="Number of subjects")
    .add_count(label="Number of events", stats="events")
    .add_part("", sections=["AEBODSYS", "AEDECOD"])
    .add_count(label="Number of subjects")
    .add_count(label="Number of events", stats="events")
    .row_labels(heading="System organ class, preferred term", width="45%")
    .title(
        "Table 14.3.1.3",
        "Non-serious adverse events in at least 15 patients",
        "Safety population",
    )
    .save(
        "adverse-events-rows.pdf",
        "adverse-events-rows.docx",
        "adverse-events-rows.rtf",
        "adverse-events-rows.xlsx",
    )
)
