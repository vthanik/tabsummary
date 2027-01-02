"""Figure: Enrollment by month

Each bar is a calendar month, and its height is the number of patients enrolled. The variable contains dates,
so the axis is a calendar with the year below the months.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adscreen = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])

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
