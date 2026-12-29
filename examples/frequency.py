"""Frequencies with a cumulative percent

How often each value occurs, the most frequent first. The two last columns add up the lines from the
top. PROC FREQ of SAS prints the same four numbers.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

table = safety.summary(
    {"RACE": "Race", "DCSREAS": "Reason for leaving the study"},
    across="stats",
    sort="subjects",
    at_least="3%",
    others="Other",
    missing=False,
).stats(categories=["n", "%", "cumulative n", "cumulative %"])

report = tr.Report(table).title(
    "Table 14.1.11", "Race and reason for leaving the study", "Safety population"
)
report.save("frequency.pdf", "frequency.docx", "frequency.rtf")
