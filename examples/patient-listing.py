"""Listing of one patient on each page, from several data sets

A profile of each patient with a serious adverse event: the medical history, the medicines and the adverse events stand
below each other. The three data sets get the same names of variables first, and `concat` puts them together. The line
above the table has the patient, the treatment, the age, the sex and the race. Two variables in an inner list share a
column.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv").sort_values(["USUBJID", "ASTDY"])
serious = adae.loc[adae["AESER"] == "Y", "USUBJID"]
history = pd.read_csv("data/admh.csv")
medicines = pd.read_csv("data/adcm.csv")
records = pd.concat(
    [
        history.rename(columns={"MHDECOD": "TERM", "MHBODSYS": "CLASS"}).assign(
            KIND="Medical history"
        ),
        medicines.rename(columns={"CMDECOD": "TERM", "CMCLAS": "CLASS"}).assign(
            KIND="Medicines"
        ),
        adae.rename(columns={"AEDECOD": "TERM", "AEBODSYS": "CLASS"}).assign(
            KIND="Adverse events"
        ),
    ]
)
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A")
(
    safety.listing(
        records[records["USUBJID"].isin(serious)],
        pages=["USUBJID", "TRT01A", "AGE", "SEX", "RACE"],
        row_groups="KIND",
        columns=[["TERM", "CLASS"], ["ASTDY", "AENDY"], ["AESEV", "AEOUT"]],
        levels={"KIND": ["Medical history", "Medicines", "Adverse events"]},
        labels={
            "USUBJID": "Patient",
            "TRT01A": "Treatment",
            "AGE": "Age",
            "SEX": "Sex",
            "RACE": "Race",
            "KIND": "Record",
            "TERM": "Term",
            "CLASS": "Class",
            "ASTDY": "First day",
            "AENDY": "Last day",
            "AESEV": "Severity",
            "AEOUT": "Outcome",
        },
    )
    .page(width="100%")
    .page_header(right="Page {page} of {pages}")
    .add_footnote("Day 1 is the day of the first dose.")
    .title(
        "Listing 16.2.7.4",
        "Profile of each patient with a serious adverse event",
        "Safety population",
    )
    .save(
        "patient-listing.pdf",
        "patient-listing.docx",
        "patient-listing.rtf",
        "patient-listing.xlsx",
    )
)
