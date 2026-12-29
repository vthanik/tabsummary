"""Extent of exposure

Duration of treatment as a numeric summary and in categories. `flags` adds a row for any condition.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.summary(
    {"TRTDURD": "Days on treatment"},
    flags={
        "At least 8 weeks": {"TRTDURD": ">=56"},
        "At least 16 weeks": {"TRTDURD": ">=112"},
        "At least 24 weeks": {"TRTDURD": ">=168"},
    },
    percent_of="group",
).stats(["n", "mean (sd)", "median (q1, q3)", "min, max"])

report = tr.Report(table).title(
    "Table 14.1.8", "Extent of exposure", "Safety population"
)
report.save("exposure.pdf", "exposure.docx", "exposure.rtf")
