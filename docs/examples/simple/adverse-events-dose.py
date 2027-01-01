import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
doses["ANY"] = doses[["SITEFL", "SYSTFL"]].max(axis=1)  # "Y" if one of them is "Y"

vaccinated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", levels={"TRT01A": ["Vaccine", "Placebo"]}
)
stats = ["n (%)", "exact ci"]

# Subjects after each dose
table = (
    vaccinated.table(
        doses,
        columns=["TRT01A", "statistics"],
        sections="DOSE",
        total=True,
        percent_of="with a record",  # the subjects who got this dose
    )
    .add_count(label="Any adverse event", where={"ANY": "Y"}, stats=stats)
    .add_count(label="Administration site event", where={"SITEFL": "Y"}, stats=stats)
    .add_count(label="Systemic event", where={"SYSTFL": "Y"}, stats=stats)
)

# Each subject once, over both doses
table = (
    table.add_part("Per subject", sections=[])
    .add_count(label="Any adverse event", where={"ANY": "Y"}, stats=stats)
    .add_count(label="Administration site event", where={"SITEFL": "Y"}, stats=stats)
    .add_count(label="Systemic event", where={"SYSTFL": "Y"}, stats=stats)
)

# Doses: the number of the dose takes the place of the subject
table = (
    table.add_part("Per dose", id="DOSEID", sections=[])
    .add_count(label="Any adverse event", where={"ANY": "Y"}, stats=stats)
    .add_count(label="Administration site event", where={"SITEFL": "Y"}, stats=stats)
    .add_count(label="Systemic event", where={"SYSTFL": "Y"}, stats=stats)
)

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
