import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adlb = pl.read_csv("data/adlb.csv")
alt = adlb.filter(pl.col("PARAMCD") == "ALT")
visits = alt.filter(pl.col("AVISITN") > 1).select("AVISIT", "AVISITN").unique()
start = alt.select("USUBJID", "BNRIND").drop_nulls().unique()
values = alt.select("USUBJID", "AVISIT", "ANRIND")
# one row for each patient and visit, also without a value at the visit
every = (
    start.select("USUBJID")
    .join(visits, how="cross")
    .join(values, on=["USUBJID", "AVISIT"], how="left")
)
# the category at baseline belongs to the patient
safety = ts.subject_data(
    adsl.join(start, on="USUBJID"), id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}
)
order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
(
    safety.table(
        every,
        row_groups=["AVISIT", "BNRIND"],
        levels={
            "AVISIT": "AVISITN",
            "BNRIND": order,
            "ANRIND": {**order, "Missing": None},
        },
        labels={"AVISIT": "Visit", "BNRIND": "Baseline", "ANRIND": "At the visit"},
    )
    .add_count("ANRIND")
    .page_breaks(keep_together="AVISIT")
    .title(
        "Table 14.3.4.13",
        "Alanine aminotransferase: shift from baseline",
        "Safety population",
    )
    .save(
        "lab-shift-missing.pdf",
        "lab-shift-missing.docx",
        "lab-shift-missing.rtf",
        "lab-shift-missing.xlsx",
    )
)
