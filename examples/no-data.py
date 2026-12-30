"""A table without events

No patient died more than 30 days after the last dose. The study report still needs the table, so it
prints the row `Any event` with `0` in each group. `.texts()` gives this row another name.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adsl, {"DTHCAUS": "Cause of death"}, where={"DTHFL": "Y", "LDDTHELD": ">30"}
).texts({"Any event": "Any death"})

report = tr.Report(table).title(
    "Table 14.3.1.12",
    "Deaths more than 30 days after the last dose",
    "Safety population",
)
report.save("no-data.pdf", "no-data.docx", "no-data.rtf")
