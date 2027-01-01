"""Figure: Spider plot, change in tumor size over time

One line per patient, from the start of treatment. `panels` draws one panel per treatment group, which
keeps the lines of 160 patients readable.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtr = pd.read_csv("data/cancer_adtr.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    labels={
        "MONTH": "Time (months)",
        "PCHG": "Change in tumor size (%)",
        "BOR": "Best response",
    },
)

figure = (
    efficacy.plot.spider(
        adtr, "PCHG", x="MONTH", panels="TRT01P", color="BOR", time_unit="months"
    )
    .add_refline(y=20, label="+20%")
    .add_refline(y=-30, label="-30%")
    .add_footnote(
        {
            "CR": "complete response",
            "PR": "partial response",
            "SD": "stable disease",
            "PD": "progressive disease",
        }
    )
)

(
    tr.Report(figure)
    .title("Figure 14.2.5", "Change from baseline in tumor size", "Full analysis set")
    .save(
        "figure-spider.pdf",
        "figure-spider.docx",
        "figure-spider.rtf",
        "figure-spider.xlsx",
    )
)
