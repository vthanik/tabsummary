"""Analysis populations by site

The populations stand beside each other here, and the sites in the lines. A patient can be in several
populations, so the data get one row for each patient and population.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")

populations = {
    "Randomized": adsl["RANDFL"] == "Y",
    "Safety": adsl["SAFFL"] == "Y",
    "Efficacy": adsl["EFFFL"] == "Y",
    "Finished the study": adsl["EOSSTT"] == "COMPLETED",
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
