"""Drug concentration by time after the dose

Each planned time is a line, and the statistics stand beside each other. A value below the limit of the
test counts as 0, and a geometric mean needs values above 0. The levels of the high dose are partly
made up: 1.5 times those of the public file.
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
        "Table 14.4.2", "Concentration in plasma (ug/mL) by time", "Treated patients"
    )
    .page(font_size=9)
)
report.save(
    "concentration-time.pdf", "concentration-time.docx", "concentration-time.rtf"
)
