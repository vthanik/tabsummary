"""Adverse events by class and term, with a row for any event in each class

The row of each class counts the subjects with any event of this class. A subject with two terms of a
class counts once in the class, so a class is not the sum of its terms. `inside` puts the terms into
their class, and `total=True` adds a column with all subjects. 100% is N.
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
        total=True,
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_count(label="Any event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="5%", sort="frequency")
    .title(
        "Table 14.3.1.2",
        "Adverse events by system organ class and preferred term",
        "Safety population",
    )
    .save(
        "adverse-events-any-event.pdf",
        "adverse-events-any-event.docx",
        "adverse-events-any-event.rtf",
        "adverse-events-any-event.xlsx",
    )
)
