"""The first of the two pages, chemotherapy, step by step."""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")

# Only the subjects of one treatment
chemotherapy = adsl[adsl["TRT01P"] == "Chemotherapy"]
subjects = ts.subject_data(chemotherapy, id="USUBJID")

table = subjects.counts(
    adae[adae["USUBJID"].isin(chemotherapy["USUBJID"])],
    {
        "AEBODSYS": "System organ class",
        "AEDECOD": "Preferred term",
        "AETOXGR": "Highest grade",
    },
    highest="AETOXGR",
    across="levels",  # one column for each grade
    levels={
        "AETOXGR": {
            "Grade 1": 1,
            "Grade 2": 2,
            "Grade 3": 3,
            "Grade 4": 4,
            "Grade 5": 5,
            "Grade 3-5": [3, 4, 5],
            "Total": [1, 2, 3, 4, 5],
        }
    },
    top_rows={"Any adverse event": "any"},
).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.6",
    "Adverse events by class, term and highest grade",
    "Safety population",
    f"Treatment: Chemotherapy (N = {subjects.n})",
)
report.save("adverse-events-chemotherapy.pdf")
