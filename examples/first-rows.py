"""First rows of the data

An article sometimes shows a few rows, so that the reader sees what was collected. `tr.Report` prints a data
frame as it is, and `.cells(when="missing")` says what an empty cell prints.
"""

import pandas as pd
import tabreport as tr

patients = pd.read_csv("data/intensive_care.csv")
(
    tr.Report(patients.head(5))
    .column_headers(
        {
            "Age": "Age\n(years)",
            "SysABP": "SysABP\n(mmHg)",
            "Height": "Height\n(cm)",
            "Weight": "Weight\n(kg)",
            "ICU": "ICU type",
            "MechVent": "Ventilated",
            "LOS": "Stay\n(days)",
            "death": "Died",
        }
    )
    .cells(when="missing", text="-")
    .theme("journal")
    .title("Table 2", "First five of 1,000 stays in intensive care")
    .save("first-rows.pdf", "first-rows.docx", "first-rows.rtf", "first-rows.xlsx")
)
