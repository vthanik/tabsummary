"""Inclusion and exclusion criteria not met

The first row counts subjects with any deviation, then a block for each kind of criterion follows. A subject
can be in several rows. The deviations are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adscreen = pd.read_csv("data/adscreen.csv")
adie = pd.read_csv("data/adie.csv")  # one row for each criterion that was not met
everybody = adscreen[["USUBJID"]].merge(adsl, how="left")
everybody["TRT01P"] = everybody["TRT01P"].fillna("Not randomized")
screened = ts.subject_data(
    everybody,
    id="USUBJID",
    by="TRT01P",
    levels={"TRT01P": ["Not randomized", "Placebo", "Low Dose", "High Dose"]},
    total=True,
)

table = ts.combine(
    [
        screened.counts(adie, flags={"Any criterion": {}}),
        screened.counts(
            adie,
            {"IETEST": "Criterion"},
            within="IECAT",
            levels={
                "IECAT": ["Inclusion criterion not met", "Exclusion criterion met"]
            },
        ),
    ]
).blank_lines()

report = tr.Report(table).title(
    "Table 14.1.5.1",
    "Inclusion and exclusion criteria not met",
    "All screened patients",
)
report.save("criteria.pdf", "criteria.docx", "criteria.rtf")
