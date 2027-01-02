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

# What stands where
table = vaccinated.table(
    doses,
    columns="TRT01A",
    stats_in_columns=True,
    row_groups="DOSE",
    total=True,
    denominator="with_record",  # the subjects who got this dose
    labels={"DOSE": "Dose"},
    count_stats=["n/N (%)", "exact ci"],
)

# Subjects after each dose
table = table.add_count(rows=events)

# Each subject once, over both doses
table = table.add_count(label="Per subject", rows=events, row_groups=[])

# Doses: the number of the dose takes the place of the subject
table = table.add_count(label="Per dose", rows=events, id="DOSEID", row_groups=[])

table = table.title(
    "Table 14.3.1.13",
    "Adverse events within 7 days after each dose",
    "Vaccinated subjects",
)
table.save(
    "adverse-events-dose.pdf",
    "adverse-events-dose.docx",
    "adverse-events-dose.rtf",
    "adverse-events-dose.xlsx",
)
