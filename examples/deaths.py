"""Deaths

The number of deaths, then the time and the cause of death. `levels` divides the days after the last
dose into two periods, and `inside` puts the causes into their period. Every period in `levels` is
shown, even with no deaths. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        levels={
            "LDDTHELD": {
                "Up to 30 days after the last dose": "<=30",
                "More than 30 days after the last dose": ">30",
            }
        },
        labels={"LDDTHELD": "Time of death", "DTHCAUS": "Cause"},
    )
    .add_count(label="Patients who died", where={"DTHFL": "Y"})
    .add_count("DTHCAUS", inside="LDDTHELD", where={"DTHFL": "Y"})
    .title("Table 14.3.2.1", "Deaths", "Safety population")
    .save("deaths.pdf", "deaths.docx", "deaths.rtf", "deaths.xlsx")
)
