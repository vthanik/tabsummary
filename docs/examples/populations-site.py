"""Analysis populations by site

The populations are shown in columns and the sites in rows. 100% is the population of the column. A patient can
belong to several populations, so the data are reshaped to one row per patient and population.
"""

import pandas as pd

import tabsummary as ts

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
# crossover=True: a patient can stand in several columns
subjects = ts.subject_data(
    members,
    id="USUBJID",
    by="POPULATION",
    levels={"POPULATION": [*populations]},
    crossover=True,
)
(
    subjects.table(labels={"COUNTRY": "Country", "SITEID": "Site"})
    .add_count("SITEID", inside="COUNTRY")
    .title("Table 14.1.5", "Analysis populations by site", "All randomized patients")
    .save(
        "populations-site.pdf",
        "populations-site.docx",
        "populations-site.rtf",
        "populations-site.xlsx",
    )
)
