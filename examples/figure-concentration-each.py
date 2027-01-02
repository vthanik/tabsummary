"""Figure: Concentration of each subject on its own page

Each page shows one subject, on a linear axis and on a logarithmic one. All pages have the same axes, so that
the subjects can be compared. The layout follows Figure 7-6 of the PHUSE paper WP-040 on pharmacokinetics. If a
subject receives several treatments, name their variable in `by` for one line for each. The data are simulated,
and only the first four subjects are shown.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

data = pd.read_csv("data/twodoses.csv")
data = data[data["HOUR"] <= 24]
top = data["LEVEL"].max()


def curve(subject, low):
    return (
        ts.plot.lines(
            data,
            "LEVEL",
            x="HOUR",
            id="SUBJECT",
            by="FORM",
            where={"SUBJECT": subject, "LEVEL": low},
        )
        .points()
        .x_axis(label="Hours after the dose", ticks="every 4", limits=(0, 24))
        .add_footnote(
            "The logarithmic axis leaves out the sample before the dose, which is 0."
        )
    )


pages = []
for subject, form in data[["SUBJECT", "FORM"]].drop_duplicates().head(4).values:
    linear = curve(subject, ">=0").y_axis(
        label="Concentration (ng/mL)", limits=(0, top)
    )
    logarithmic = curve(subject, ">0").y_axis(
        label="Concentration (ng/mL), logarithmic", scale="log", limits=(1, top)
    )
    figure = ts.plot.combine([linear, logarithmic]).layout(width=9, height=4.5)
    pages.append(
        tr.Report(figure).title(
            "Figure 14.4.4",
            "Drug concentration of each subject",
            f"Subject {subject}, {form}",
        )
    )
tr.Report(pages).save(
    "figure-concentration-each.pdf",
    "figure-concentration-each.docx",
    "figure-concentration-each.rtf",
    "figure-concentration-each.xlsx",
)
