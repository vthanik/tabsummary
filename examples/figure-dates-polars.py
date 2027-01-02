import polars as pl
import tabreport as tr

import tabsummary as ts

adscreen = pl.read_csv("data/adscreen.csv", try_parse_dates=True)

figure = (
    ts.plot.histogram(
        adscreen,
        "RANDDT",
        id="USUBJID",
        where={"RANDDT": "not missing"},
        binwidth="month",
        stats="n",
        labels={"RANDDT": "Date of randomization"},
    )
    .x_axis(ticks="every 3 months")
    .y_axis(label="Number of patients")
)

tr.Report(figure).title(
    "Figure 14.1.1.1", "Enrollment by month", "All randomized patients"
).save("figure-dates.pdf", "figure-dates.docx", "figure-dates.rtf", "figure-dates.xlsx")
