"""Enrollment by month, cumulative

The number of patients enrolled in each month, and the cumulative number at the end of the month. A month
without enrollment has a row too, because `levels` lists every month. `stats_in_columns=True` puts the
numbers beside each other.
"""

import pandas as pd

import tabsummary as ts

adscreen = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
randomized = adscreen[adscreen["RANDDT"].notna()]
randomized = randomized.assign(MONTH=randomized["RANDDT"].dt.strftime("%Y-%m"))
months = pd.period_range(
    randomized["RANDDT"].min(), randomized["RANDDT"].max(), freq="M"
)
(
    ts.table(
        randomized,
        id="USUBJID",
        stats_in_columns=True,
        levels={"MONTH": {month.strftime("%B %Y"): str(month) for month in months}},
        labels={"MONTH": "Month"},
    )
    .add_count("MONTH", stats=["n", "cumulative n", "cumulative %"])
    .title(
        "Table 14.1.1.1", "Enrollment by month, cumulative", "All randomized patients"
    )
    .save(
        "enrolment-month.pdf",
        "enrolment-month.docx",
        "enrolment-month.rtf",
        "enrolment-month.xlsx",
    )
)
