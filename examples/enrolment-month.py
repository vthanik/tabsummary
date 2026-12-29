"""Enrollment by month, cumulative

The number of patients enrolled in each month, and the cumulative number at the end of the month. A month
without enrollment has a row too, because `levels` lists every month.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adscreen = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
randomized = adscreen[adscreen["RANDDT"].notna()]
randomized = randomized.assign(MONTH=randomized["RANDDT"].dt.strftime("%Y-%m"))

months = pd.period_range(
    randomized["RANDDT"].min(), randomized["RANDDT"].max(), freq="M"
)

table = ts.counts(
    randomized,
    {"MONTH": "Month"},
    id="USUBJID",
    levels={"MONTH": {month.strftime("%B %Y"): str(month) for month in months}},
    across="stats",
).stats(["n", "cumulative n", "cumulative %"])

report = (
    tr.Report(table)
    .title(
        "Table 14.1.1.1", "Enrollment by month, cumulative", "All randomized patients"
    )
    .page(font_size=9)
)
report.save("enrolment-month.pdf", "enrolment-month.docx", "enrolment-month.rtf")
