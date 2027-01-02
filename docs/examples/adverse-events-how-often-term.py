"""Number of events per patient, for each preferred term

How many patients had a term once, and how many had it several times? pandas counts the events of each patient
and term, and `levels` makes classes of these numbers. The classes of a term add up to its first row. 100% is N.
The layout follows Table 7.3 of the PHUSE paper on safety topics of interest.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
terms = ["Pruritus", "Erythema", "Rash", "Skin irritation"]
skin = adae[(adae["TRTEMFL"] == "Y") & adae["AEDECOD"].isin(terms)]
skin = pd.concat(
    [skin.assign(TERM="Any of the four events"), skin.assign(TERM=skin["AEDECOD"])]
)
often = skin.groupby(["USUBJID", "TERM"]).size().reset_index(name="EVENTS")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        often,
        per_subject={"EVENTS": "highest"},
        levels={
            "TERM": ["Any of the four events", *terms],
            "EVENTS": {
                "1 event": 1,
                "2 or 3 events": [2, 3],
                "4 or more events": ">=4",
            },
        },
        labels={"TERM": "Preferred term", "EVENTS": "Events per patient"},
    )
    .add_count("EVENTS", inside="TERM")
    .title(
        "Table 14.3.1.55",
        "Patients by their number of events, four skin events",
        "Safety population",
    )
    .save(
        "adverse-events-how-often-term.pdf",
        "adverse-events-how-often-term.docx",
        "adverse-events-how-often-term.rtf",
        "adverse-events-how-often-term.xlsx",
    )
)
