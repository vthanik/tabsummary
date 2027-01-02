import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv")
events = adae.filter(pl.col("TRTEMFL") == "Y")
itch = events.filter(pl.col("AEDECOD").is_in(["Pruritus", "Application site pruritus"]))
for name, rows in {"EVENTS": events, "ITCH": itch}.items():
    number = rows.group_by("USUBJID").len(name)
    adsl = adsl.join(number, on="USUBJID", how="left")
adsl = adsl.with_columns(pl.col("EVENTS", "ITCH").fill_null(0))
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
classes = {"None": 0, "1": 1, "2 or 3": [2, 3], "4 or more": ">=4"}
(
    safety.table(
        levels={"EVENTS": classes, "ITCH": classes},
        labels={"EVENTS": "Adverse events", "ITCH": "Pruritus events"},
    )
    .add_count("EVENTS", "ITCH")
    .title(
        "Table 14.3.1.9", "Number of adverse events per patient", "Safety population"
    )
    .save(
        "adverse-events-how-often.pdf",
        "adverse-events-how-often.docx",
        "adverse-events-how-often.rtf",
        "adverse-events-how-often.xlsx",
    )
)
