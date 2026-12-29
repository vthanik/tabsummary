"""Frequencies with cumulative percentages

The frequency of each category, the most frequent first. The last two columns are cumulative. The table
has the same four statistics as PROC FREQ in SAS.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", where={"SAFFL": "Y"})

table = safety.summary(
    {"RACE": "Race", "DCSREAS": "Reason for discontinuation"},
    across="stats",
    sort="subjects",
    at_least="3%",
    others="Other",
    missing=False,
).stats(categories=["n", "%", "cumulative n", "cumulative %"])

report = tr.Report(table).title(
    "Table 14.1.11", "Race and reason for discontinuation", "Safety population"
)
report.save("frequency.pdf", "frequency.docx", "frequency.rtf")
