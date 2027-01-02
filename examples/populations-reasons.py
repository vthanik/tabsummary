"""Why subjects are not in the efficacy population

From the safety population to the efficacy population: first those who left because they withdrew, then those
left out for another reason, and last those who remain. 100% is all subjects of the safety population. The reasons
are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adexcl = pd.read_csv("data/adexcl.csv")  # one row for each subject who is left out
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# A subject who is not in adexcl is in the efficacy population
everybody = adsl[["USUBJID"]].merge(adexcl, how="left").fillna({"KIND": "In"})
(
    safety.table(
        everybody,
        total=True,
        levels={
            "KIND": {
                "Excluded because of withdrawal": "Withdrawal",
                "Excluded for another reason": "Other",
                "In the efficacy population": "In",
            }
        },
        labels={"KIND": "Group", "REASON": "Reason"},
    )
    .add_count("REASON", inside="KIND", sort=ts.FREQUENCY)
    .title(
        "Table 14.1.4.1",
        "From the safety population to the efficacy population",
        "Safety population",
    )
    .save(
        "populations-reasons.pdf",
        "populations-reasons.docx",
        "populations-reasons.rtf",
        "populations-reasons.xlsx",
    )
)
