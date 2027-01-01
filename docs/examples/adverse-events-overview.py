"""Overview of adverse events

Each row of `rows` has its text and its condition, and `{}` counts all events. A subject counts once in
each row, and 100% is N. An event with a missing relationship counts as related, which is the
conservative choice: this is the `None` in the program.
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
            "Related to study drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
            "Severe": {"AESEV": "SEVERE"},
            "Serious": {"AESER": "Y"},
            "Fatal": {"AEOUT": "FATAL"},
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
