"""One page for each laboratory test

A loop creates one table per test, and the list of tables is saved to one file. The title of each page
names the test.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

tests = {
    "ALT": "Alanine aminotransferase (U/L)",
    "BILI": "Bilirubin (umol/L)",
    "CREAT": "Creatinine (umol/L)",
}
reports = []
for code, name in tests.items():
    table = safety.over_time(
        adlb,
        {"AVAL": "Value", "CHG": "Change"},
        time="AVISIT",
        where={"PARAMCD": code},
        across="values",
    ).stats(["n", "mean (sd)", "median", "min, max"])
    report = tr.Report(table).title(
        "Table 14.3.4.5", "Laboratory values by visit", "Safety population", name
    )
    reports.append(report.page(page_header={"right": "Page {page} of {npages}"}))

tr.save(reports, "one-page-each.pdf", "one-page-each.docx", "one-page-each.rtf")
