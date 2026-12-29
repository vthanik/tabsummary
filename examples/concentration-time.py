"""Drug concentration by time after the dose

Each row is a planned sampling time, and the statistics are shown in columns. Values below the limit of
quantification count as 0. The geometric mean requires values above 0. The concentrations of the high
dose are partly simulated: 1.5 times those in the public file.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adpc = pd.read_csv("data/adpc.csv").merge(adsl[["USUBJID", "TRT01A"]])

table = (
    ts.over_time(
        adpc,
        {"AVAL": "Concentration"},
        id="USUBJID",
        time="HOUR",
        within="TRT01A",
        across="stats",
        levels={"TRT01A": ["Low Dose", "High Dose"]},
        labels={"HOUR": "Hours"},
    )
    .stats(
        ["n", "mean", "sd", "median", "min", "max", "geometric mean", "geometric cv"]
    )
    .precision(".3g")
)

report = (
    tr.Report(table)
    .title(
        "Table 14.4.2",
        "Plasma concentration (ug/mL) by time after the dose",
        "Treated patients",
    )
    .page(font_size=9)
)
report.save(
    "concentration-time.pdf", "concentration-time.docx", "concentration-time.rtf"
)
