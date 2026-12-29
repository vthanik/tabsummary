"""Protocol deviations

A deviation is anything that was not done as the study plan says. A patient can stand in more than one
line. The deviations are made up, because the public study has none.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
addv = pd.read_csv("data/addv.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    addv,
    {"DVCAT": "Category", "DVTERM": "Deviation"},
    top_rows={"Any deviation": "any", "Number of deviations": "events"},
)

report = tr.Report(table).title(
    "Table 14.1.3", "Protocol deviations", "Safety population"
)
report.save("deviations.pdf", "deviations.docx", "deviations.rtf")
