"""Adverse events with one column for each grade

One page for each treatment. The columns are the highest grade of the subject, a column for grade 3 or
higher, and the total. `split_by` makes one set of subjects for each treatment. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID")

grades = {f"Grade {grade}": grade for grade in range(1, 6)}
grades |= {"Grade 3-5": [3, 4, 5], "Total": [1, 2, 3, 4, 5]}

reports = []
size = adsl["TRT01P"].value_counts()
for treatment, subjects in safety.split_by("TRT01P").items():
    table = subjects.counts(
        adae,
        {
            "AEBODSYS": "System organ class",
            "AEDECOD": "Preferred term",
            "AETOXGR": "Highest grade",
        },
        highest="AETOXGR",
        across="levels",
        levels={"AETOXGR": grades},
        top_rows={"Any adverse event": "any"},
    ).blank_lines()
    report = tr.Report(table).title(
        "Table 14.3.1.6",
        "Adverse events by class, term and highest grade",
        "Safety population",
        f"Treatment: {treatment} (N = {size[treatment]})",
    )
    reports.append(report)

tr.save(
    reports,
    "adverse-events-grade-columns.pdf",
    "adverse-events-grade-columns.docx",
    "adverse-events-grade-columns.rtf",
)
