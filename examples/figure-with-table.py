"""Figure with a table on the same page

A box plot of a laboratory test at each visit, and the numbers of the same visits below it. `tr.one_page`
puts both on one page with one title and one set of footnotes. `tr.one_page([[figure, table]])` puts them
beside each other.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
alt = adlb[adlb["PARAMCD"] == "ALT"]
visits = {"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]}
names = {"AVAL": "ALT (U/L)", "AVISIT": "Visit"}

figure = safety.plot.boxplot(alt, "AVAL", x="AVISIT", levels=visits, labels=names)
figure = figure.axis_table(visible=False)  # the table below has the numbers
table = safety.table(alt, row_groups="AVISIT", levels=visits, labels=names).add_summary(
    "AVAL", stats=["n", "mean (sd)", "median (min, max)"]
)
(
    tr.one_page([figure, table])
    .page(orientation="portrait")
    .title("Figure 14.3.4.9", "Alanine aminotransferase by visit", "Safety population")
    .save(
        "figure-with-table.pdf",
        "figure-with-table.docx",
        "figure-with-table.rtf",
        "figure-with-table.xlsx",
    )
)
