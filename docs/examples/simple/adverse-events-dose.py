import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/vax_adsl.csv")
doses = pd.read_csv("data/vax_doses.csv")  # one row for each dose of a subject
doses["ANY"] = doses[["SITEFL", "SYSTFL"]].max(axis=1)  # "Y" if one of them is "Y"

events = {
    "Any adverse event": {"ANY": "Y"},
    "Administration site event": {"SITEFL": "Y"},
    "Systemic event": {"SYSTFL": "Y"},
}
arms = {"TRT01A": ["Vaccine", "Placebo"]}

# Subjects after each dose
each_dose = ts.counts(
    doses,
    flags=events,
    id="USUBJID",
    out_of=adsl,
    by="TRT01A",
    levels=arms,
    total=True,
    within="DOSE",
    percent_of="DOSE",
    across="stats",
    top_rows={"Number of subjects": "n"},
)
# Each subject once, over both doses
per_subject = ts.counts(
    doses,
    flags=events,
    id="USUBJID",
    out_of=adsl,
    by="TRT01A",
    levels=arms,
    total=True,
    across="stats",
    top_rows={"Number of subjects": "n"},
)
# Doses: the number of the dose takes the place of the subject
of_doses = doses.merge(adsl).drop(columns="USUBJID")
per_dose = ts.counts(
    of_doses,
    flags=events,
    id="DOSEID",
    out_of=of_doses,
    by="TRT01A",
    levels=arms,
    total=True,
    across="stats",
    top_rows={"Number of doses": "n"},
)

table = ts.combine({"": each_dose, "Per subject": per_subject, "Per dose": per_dose})
table = table.stats(categories=["n (%)", "percent ci"], percent_ci="exact")
table = table.show_n(False).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.13",
    "Adverse events within 7 days after each dose",
    "Vaccinated subjects",
)
report.save("adverse-events-dose.pdf")
