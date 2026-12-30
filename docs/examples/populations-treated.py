"""Analysis populations with a column for all treated subjects

`pool` adds a column that joins groups, here everybody who was treated, with the drug or with placebo.
Screened subjects without treatment have their own column, so the last column counts everybody.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adscreen = pd.read_csv("data/adscreen.csv")
screened = adscreen[["USUBJID"]].merge(adsl, how="left")
screened["TRT01A"] = screened["TRT01A"].fillna("Not treated")

everybody = ts.subject_data(
    screened,
    id="USUBJID",
    by="TRT01A",
    levels={"TRT01A": ["Not treated", "Placebo", "Low Dose", "High Dose"]},
    pool={"All treated": ["Placebo", "Low Dose", "High Dose"]},
    total=True,
)
table = everybody.counts(
    screened,
    flags={
        "Screened": {},
        "Randomized": {"RANDFL": "Y"},
        "Safety population": {"SAFFL": "Y"},
        "Efficacy population": {"EFFFL": "Y"},
    },
).headings("row", names=["Population"])

report = tr.Report(table).title(
    "Table 14.1.4.2", "Analysis populations", "All screened subjects"
)
report.save(
    "populations-treated.pdf", "populations-treated.docx", "populations-treated.rtf"
)
