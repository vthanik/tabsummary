"""Figure: Cumulative distribution of the change from baseline

Read the curve at any value: it says how many patients had this change or a better one. On this memory
score a lower value is better. The line at -4 is one possible definition of "better", and the legend
counts who reached it.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adqs = pd.read_csv("data/adqs.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"EFFFL": "Y"},
    levels={"TRT01P": ["Placebo", "Low Dose", "High Dose"]},
    labels={"TRT01P": "Treatment"},
)

figure = efficacy.plot.ecdf(
    adqs,
    "CHG",
    where={"AVISIT": "Week 24"},
    x_lines={-4: "4 points better"},
    x_axis={"label": "Change from baseline in ADAS-Cog (11)"},
)

report = tr.figure(figure).title(
    "Figure 14.2.6",
    "ADAS-Cog (11): change from baseline at week 24",
    "Efficacy population",
)
report.save("figure-ecdf.pdf", "figure-ecdf.docx", "figure-ecdf.rtf")
