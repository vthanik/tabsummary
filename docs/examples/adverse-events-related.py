"""Adverse events by relationship to study drug

For each treatment two columns: `Not related` and `Related`. A subject with both kinds of events of a
term counts once, as related. `per_subject` says so: the last value of its list counts. A missing
relationship counts as related. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        columns=["TRT01A", "AEREL"],
        where={"TRTEMFL": "Y"},
        per_subject={"AEREL": ["NONE", "REMOTE", "POSSIBLE", "PROBABLE", None]},
        levels={
            "AEREL": {
                "Not related": ["NONE", "REMOTE"],
                "Related": ["POSSIBLE", "PROBABLE", None],
            }
        },
        labels={"AEDECOD": "Preferred term"},
    )
    .add_count("AEDECOD", at_least="10%", sort=ts.FREQUENCY)
    .title(
        "Table 14.3.1.5",
        "Adverse events by relationship to study drug",
        "Safety population",
    )
    .save(
        "adverse-events-related.pdf",
        "adverse-events-related.docx",
        "adverse-events-related.rtf",
        "adverse-events-related.xlsx",
    )
)
