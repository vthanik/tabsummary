"""Pharmacokinetic parameters: all statistics

The full list of statistics for each parameter: the usual ones, the geometric ones, and the SD of the
logarithms.
"""

import numpy as np
import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adpp = pd.read_csv("data/adpp.csv")
treated = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"TRT01A": ["Low Dose", "High Dose"]}
)


def sd_of_logs(values):
    return np.log(np.asarray(values, dtype=float)).std(ddof=1)


table = (
    treated.summary(
        adpp,
        {"AVAL": "Parameter"},
        within="PARAM",
        where={"PARAMCD": ["AUCLST", "CMAX", "LAMZHL"]},
    )
    .stats(
        [
            "n",
            "mean",
            "mean ci",
            "sd",
            "median",
            "min, max",
            "geometric mean",
            "geometric mean ci",
            "geometric cv",
            sd_of_logs,
        ]
    )
    .precision(".3g")
    .texts({"Sd of logs": "SD of logs"})
    .blank_lines()
)

report = (
    tr.Report(table)
    .title(
        "Table 14.4.3",
        "Pharmacokinetic parameters: all statistics",
        "Pharmacokinetic population",
    )
    .page(keep_together=True)
)
report.save("pk-parameters.pdf", "pk-parameters.docx", "pk-parameters.rtf")
