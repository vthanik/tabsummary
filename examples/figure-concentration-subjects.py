"""Figure: Drug concentration of each subject, with the mean

A thin line for each subject and a thick line for the mean, in one panel for each form of the drug. The marks
stand at the hours that matter and not at equal distances: every 4 hours after a dose, and then at 24 and 48
hours. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

data = pd.read_csv("data/twodoses.csv")

figure = (
    ts.plot.lines(
        data,
        "LEVEL",
        x="HOUR",
        id="SUBJECT",
        by="FORM",
        stats="mean",
        panels="FORM",
    )
    .legend(visible=False)
    .x_axis(
        ticks=[0, 4, 8, 12, 24, 28, 32, 36, 48],
        label="Hours after the first dose",
    )
    .y_axis(label="Concentration (ng/mL)")
    .add_refline(x=0, label="Dose 1")
    .add_refline(x=24, label="Dose 2")
    .layout(width=9, height=4.5)
)

tr.Report(figure).title(
    "Figure 14.4.2",
    "Drug concentration of each subject, with the mean",
    "All subjects",
).save(
    "figure-concentration-subjects.pdf",
    "figure-concentration-subjects.docx",
    "figure-concentration-subjects.rtf",
    "figure-concentration-subjects.xlsx",
)
