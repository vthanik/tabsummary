"""Drug concentrations: all statistics beside each other

One row for each time point. The column BLQ counts the values below the limit of quantification (BLQ), which
are 0 in the data. A function of your own can stand beside the names of the package: `below_limit` and
`sd_of_logs` give two columns here. They get the values of one cell and return a number.
"""

import numpy as np
import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adpc = pd.read_csv("data/adpc.csv").merge(adsl[["USUBJID", "TRT01A"]])


def below_limit(values):
    return int((np.asarray(values) == 0).sum())


def sd_of_logs(values):
    values = np.asarray(values, dtype=float)
    return np.log(values[values > 0]).std(ddof=1) if (values > 0).sum() > 1 else None


table = (
    ts.over_time(
        adpc,
        "AVAL",
        time="HOUR",
        id="USUBJID",
        within={"TRT01A": "Treatment"},
        across="stats",
        levels={"TRT01A": ["Low Dose", "High Dose"]},
        labels={"HOUR": "Hours"},
    )
    .stats(
        ["n", below_limit, "mean", "sd", "mean ci", sd_of_logs, "median", "min", "max"]
    )
    .precision(".3g")
    .texts({"Below limit": "BLQ", "Sd of logs": "SD of logs"})
    .headings("column")
    .blank_lines()
)

report = (
    tr.Report(table)
    .title(
        "Table 14.4.2",
        "Drug concentrations (ug/mL) at each time point",
        "Pharmacokinetic population",
    )
    .footnote(
        "BLQ = number of values below the limit of quantification, which count as 0."
    )
)
report.save(
    "concentration-statistics.pdf",
    "concentration-statistics.docx",
    "concentration-statistics.rtf",
)
