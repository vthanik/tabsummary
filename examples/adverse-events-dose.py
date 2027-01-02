"""Adverse events after each dose, for each subject and for each dose

The first two blocks count the subjects after each dose. 100% is the subjects who got this dose. "Per
subject" counts each subject once over both doses. "Per dose" counts doses instead: `id="DOSEID"` says
that each dose counts for itself. Beside each percentage stands its exact 95% confidence interval. The
data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
doses["ANY"] = doses[["SITEFL", "SYSTFL"]].max(axis=1)  # "Y" if one of them is "Y"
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
        columns="TRT01A",
        stats_in_columns=True,
        row_groups="DOSE",
        total=True,
        denominator="with_record",
        labels={"DOSE": "Dose"},
        count_stats=["n/N (%)", "exact ci"],
    )
    .add_count(rows=events)
    .add_count(label="Per subject", rows=events, row_groups=[])
    .add_count(label="Per dose", rows=events, id="DOSEID", row_groups=[])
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
