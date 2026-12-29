"""Figure: Spider plot, change in tumor size over time

One line per patient, from the start of treatment. `panels` draws one panel per treatment group, which
keeps the lines of 160 patients readable.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtr = pd.read_csv("data/cancer_adtr.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

figure = efficacy.plot.spider(
    adtr,
    "PCHG",
    "MONTH",
    panels="TRT01P",
    y_lines={20: "+20%", -30: "-30%"},
    x_axis={"label": "Months"},
    y_axis={"label": "Change in tumor size (%)"},
)

report = tr.figure(figure).title(
    "Figure 14.2.5", "Change from baseline in tumor size", "Full analysis set"
)
report.save("figure-spider.pdf", "figure-spider.docx", "figure-spider.rtf")
