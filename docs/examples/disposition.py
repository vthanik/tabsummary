"""Subject disposition

Two columns in one table: completion status, and the reason for discontinuation. The reason applies only
to patients who discontinued, so an empty reason is not counted as `Missing`.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adsl,
    {"EOSSTT": "Status", "DCSREAS": "Reason"},
    missing=False,
    levels={"EOSSTT": {"Completed": "COMPLETED", "Discontinued": "DISCONTINUED"}},
)

report = tr.Report(table).title(
    "Table 14.1.2", "Disposition of patients", "Safety population"
)
report.save("disposition.pdf", "disposition.docx", "disposition.rtf")
