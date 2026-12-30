"""Why subjects are not in the efficacy population

From one population to the next: those who left because they withdrew, those left out for another reason,
and those who remain. The reasons are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adexcl = pd.read_csv("data/adexcl.csv")  # one row for each subject who is left out
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

everybody = adsl[["USUBJID"]].merge(adexcl, how="left").fillna({"KIND": "In"})
table = safety.counts(
    everybody,
    {"KIND": "Group", "REASON": "Reason"},
    missing=False,
    levels={
        "KIND": {
            "Left out because of withdrawal": "Withdrawal",
            "Left out for another reason": "Other",
            "In the efficacy population": "In",
        }
    },
).blank_lines()

report = tr.Report(table).title(
    "Table 14.1.4.1",
    "From the safety population to the efficacy population",
    "Safety population",
)
report.save(
    "populations-reasons.pdf", "populations-reasons.docx", "populations-reasons.rtf"
)
