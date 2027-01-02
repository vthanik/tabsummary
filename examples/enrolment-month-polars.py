import polars as pl

import tabsummary as ts

adscreen = pl.read_csv("data/adscreen.csv", try_parse_dates=True)
randomized = adscreen.drop_nulls("RANDDT").with_columns(
    MONTH=pl.col("RANDDT").dt.month_start()
)
first, last = randomized["MONTH"].min(), randomized["MONTH"].max()
months = pl.date_range(first, last, "1mo", eager=True)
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
