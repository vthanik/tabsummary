import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/vax_adsl.csv")
doses = pl.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
# "Y" if one of them is "Y"
doses = doses.with_columns(ANY=pl.max_horizontal("SITEFL", "SYSTFL"))
vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
events = {
    "Any adverse event": {"ANY": "Y"},
    "Administration site event": {"SITEFL": "Y"},
    "Systemic event": {"SYSTFL": "Y"},
}
(
    vaccinated.table(
        doses,
        columns=["TRT01A", ts.STATS],
        sections="DOSE",
        total=True,
        percent_of=ts.WITH_RECORD,
        labels={"DOSE": "Dose"},
        count_stats=["n/N (%)", "exact ci"],
    )
    .add_count(rows=events)
    .add_count(label="Per subject", rows=events, sections=[])
    .add_count(label="Per dose", rows=events, id="DOSEID", sections=[])
    .title(
        "Table 14.3.1.13",
        "Adverse events within 7 days after each dose",
        "Vaccinated subjects",
    )
    .save(
        "adverse-events-dose.pdf",
        "adverse-events-dose.docx",
        "adverse-events-dose.rtf",
        "adverse-events-dose.xlsx",
    )
)
