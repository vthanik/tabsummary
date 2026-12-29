"""Analysis populations by site

The populations are shown in columns and the sites in rows. A patient can belong to several populations, so
the data are reshaped to one row per patient and population.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")

populations = {
    "Randomized": adsl["RANDFL"] == "Y",
    "Safety": adsl["SAFFL"] == "Y",
    "Efficacy": adsl["EFFFL"] == "Y",
    "Completed the study": adsl["EOSSTT"] == "COMPLETED",
}
members = pd.concat(
    [adsl[inside].assign(POPULATION=name) for name, inside in populations.items()]
)

table = ts.counts(
    members,
    {"COUNTRY": "Country", "SITEID": "Site"},
    by="POPULATION",
    id="USUBJID",
    out_of=members,
    levels={"POPULATION": [*populations]},
    sort="alphabet",
)

report = tr.Report(table).title(
    "Table 14.1.5", "Analysis populations by site", "All randomized patients"
)
report.save("populations-site.pdf", "populations-site.docx", "populations-site.rtf")
