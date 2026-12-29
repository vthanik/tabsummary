"""Deaths

The number of deaths, then the time and the cause of death. `levels` divides the days after the last dose
into two periods. Every period in `levels` is shown, even with no deaths.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adsl,
    {"LDDTHELD": "Time of death", "DTHCAUS": "Cause"},
    where={"DTHFL": "Y"},
    levels={
        "LDDTHELD": {
            "Up to 30 days after the last dose": "<=30",
            "More than 30 days after the last dose": ">30",
        }
    },
    top_rows={"Patients who died": "any"},
)

report = tr.Report(table).title("Table 14.3.2.1", "Deaths", "Safety population")
report.save("deaths.pdf", "deaths.docx", "deaths.rtf")
