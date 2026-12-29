"""Medical history

The same function as for adverse events, with the conditions listed below their class. A patient who had a
condition twice is counted once.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
admh = pd.read_csv("data/admh.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    admh,
    {"MHBODSYS": "Class", "MHDECOD": "Condition"},
    top_rows={"Any condition": "any"},
    at_least="10%",
)

report = tr.Report(table).title("Table 14.1.6", "Medical history", "Safety population")
report.save("medical-history.pdf", "medical-history.docx", "medical-history.rtf")
