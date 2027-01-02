import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv")
terms = ["Pruritus", "Erythema", "Rash", "Skin irritation"]
skin = adae.filter(pl.col("TRTEMFL") == "Y", pl.col("AEDECOD").is_in(terms))
skin = pl.concat(
    [
        skin.with_columns(TERM=pl.lit("Any of the four events")),
        skin.with_columns(TERM=pl.col("AEDECOD")),
    ]
)
often = skin.group_by("USUBJID", "TERM").len("EVENTS")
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
