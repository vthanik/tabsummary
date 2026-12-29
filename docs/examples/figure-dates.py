"""Figure: Enrollment by month

Each bar is a calendar month, and its height is the number of patients enrolled. The column contains dates,
so the axis is a calendar with the year below the months.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adscreen = pd.read_csv("data/adscreen.csv", parse_dates=["RANDDT"])
randomized = adscreen[adscreen["RANDDT"].notna()]

figure = ts.plot.histogram(
    randomized,
    "RANDDT",
    id="USUBJID",
    width="month",
    stats="n",
    x_axis={"label": "Date of randomization", "ticks": "every 3 months"},
    y_axis={"label": "Number of patients"},
)

report = tr.figure(figure).title(
    "Figure 14.1.1.1", "Enrollment by month", "All randomized patients"
)
report.save("figure-dates.pdf", "figure-dates.docx", "figure-dates.rtf")
