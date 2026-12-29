"""Figure with a table on the same page

A box plot of a laboratory test at each visit, and the numbers of the same visits below it. `tr.one_page`
puts both on one page with one title and one set of footnotes. `tr.one_page([[figure, table]])` puts them
beside each other.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

test = {
    "time": "AVISIT",
    "where": {"PARAMCD": "ALT"},
    "levels": {"AVISIT": ["Baseline", "Week 8", "Week 16", "Week 24"]},
}
figure = safety.plot.boxplot(
    adlb,
    "AVAL",
    x_axis={"label": "Visit"},
    y_axis={"label": "ALT (U/L)"},
    numbers_below=False,
    **test,
)
table = safety.over_time(adlb, {"AVAL": "ALT (U/L)"}, **test).stats(
    ["n", "mean (sd)", "median (min, max)"]
)

report = (
    tr.one_page([figure, table])
    .title("Figure 14.3.4.9", "Alanine aminotransferase by visit", "Safety population")
    .page(orientation="portrait", font_size=9)
)
report.save("figure-with-table.pdf", "figure-with-table.docx", "figure-with-table.rtf")
