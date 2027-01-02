"""Adverse events by grade group

Three columns for each treatment: any grade, grade 3-4 and grade 5. Each patient counts with the highest
grade in the row. `levels` names the columns and the grades in them, and a grade can be part of several
columns. 100% is N.

The study recorded the severity and no grades. The program makes them: mild is 1, moderate is 2, severe
is 3, and a fatal event is 5.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
grades = adae["AESEV"].map({"MILD": 1, "MODERATE": 2, "SEVERE": 3})
adae["GRADE"] = grades.mask(adae["AEOUT"] == "FATAL", 5)
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        columns=["TRT01A", "GRADE"],
        where={"TRTEMFL": "Y"},
        per_subject={"GRADE": "highest"},
        levels={
            "GRADE": {"Any grade": [1, 2, 3, 4, 5], "Grade 3-4": [3, 4], "Grade 5": 5}
        },
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_count(rows="Total subjects with an event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="10%", sort=ts.FREQUENCY)
    .title("Table 14.3.1.4", "Adverse events by grade group", "Safety population")
    .save(
        "adverse-events-grade.pdf",
        "adverse-events-grade.docx",
        "adverse-events-grade.rtf",
        "adverse-events-grade.xlsx",
    )
)
