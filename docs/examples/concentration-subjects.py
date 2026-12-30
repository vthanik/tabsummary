"""Drug concentrations: each subject

Every single value, with the statistics of each dose below. A value below the limit of quantification prints
as `<BLQ`. The raised letters mark two reasons, which are made up here: a sample that was taken late still
counts, and the samples after a subject vomited do not. To keep the page short, only the first five subjects
of each dose are shown.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adpc = pd.read_csv("data/adpc.csv").merge(adsl[["USUBJID", "TRT01A"]])
subjects = adpc.drop_duplicates("USUBJID").sort_values("USUBJID")
first = subjects.groupby("TRT01A").head(5)["USUBJID"]

table = (
    ts.listing(
        adpc[adpc["USUBJID"].isin(first)],
        "AVAL",
        rows={"USUBJID": "Subject"},
        columns={"HOUR": "Hours after the dose"},
        within={"TRT01A": "Treatment"},
        text="AVALC",
        marks={"Sample taken 25 minutes late": {"USUBJID": "01-701-1111", "HOUR": 4}},
        exclude={"Vomited after the dose": {"USUBJID": "01-701-1133", "HOUR": ">=2"}},
        levels={"TRT01A": ["Low Dose", "High Dose"]},
    )
    .stats(["n", "mean", "sd", "median", "min", "max"])
    .precision(".3g")
)

report = (
    tr.Report(table)
    .title(
        "Table 14.4.1",
        "Drug concentrations (ug/mL) of each subject",
        "Pharmacokinetic population",
    )
    .footnote("BLQ = below the limit of quantification.")
)
report.save(
    "concentration-subjects.pdf",
    "concentration-subjects.docx",
    "concentration-subjects.rtf",
)
