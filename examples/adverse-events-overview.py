"""Overview of adverse events

Each row of `rows` has its text and its condition, and `{}` counts all events. A subject counts once in
each row, and 100% is N. An event with a missing relationship counts as related, which is the
conservative choice: this is the `None` in the program.

In these public data, the three fatal events are not marked as serious. In a trial, an event that leads to
death is serious, so check `AESER` if you see this in your data.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(adae, where={"TRTEMFL": "Y"})
    .add_count(
        rows={
            "Any adverse event": {},
            "Any drug-related adverse event": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
            "Any severe adverse event": {"AESEV": "SEVERE"},
            "Any serious adverse event": {"AESER": "Y"},
            "Any adverse event leading to death": {"AEOUT": "FATAL"},
        }
    )
    .title("Table 14.3.1.1", "Overview of adverse events", "Safety population")
    .save(
        "adverse-events-overview.pdf",
        "adverse-events-overview.docx",
        "adverse-events-overview.rtf",
        "adverse-events-overview.xlsx",
    )
)
