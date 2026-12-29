"""Progression-free survival by stage, one page each

`split_by` divides the patients into subgroups. Each page shows one stage, and N in the column headings is
the number of patients with this stage.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adtte = pd.read_csv("data/cancer_adtte.csv")
efficacy = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01P",
    where={"ITTFL": "Y"},
    levels={"TRT01P": ["Chemotherapy", "New drug"]},
)

reports = []
for stage, patients in efficacy.split_by("STAGE").items():
    table = patients.survival(
        adtte,
        time={"AVAL": "Progression-free survival (months)"},
        event={"CNSR": 0},
        where={"PARAMCD": "PFS"},
        at=[6, 9, 12],
    )
    report = tr.Report(table).title(
        "Table 14.2.5",
        "Progression-free survival by stage",
        "Full analysis set",
        f"Stage: {stage}",
    )
    reports.append(report.page(page_header={"right": "Page {page} of {npages}"}))

tr.save(reports, "survival-stage.pdf", "survival-stage.docx", "survival-stage.rtf")
