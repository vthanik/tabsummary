"""Concomitant medications

Medications by class and name. A patient who takes two medications of the same class is counted once in the
row of the class. The number of a class also includes its medications that are too rare to have a row.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adcm = pd.read_csv("data/adcm.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(adcm, labels={"CMCLAS": "Class", "CMDECOD": "Medication"})
    .add_count(label="Any other medication")
    .add_count("CMDECOD", inside="CMCLAS", at_least=3, sort="frequency")
    .title(
        "Table 14.1.7",
        "Concomitant medications taken by at least 3 patients in any group",
        "Safety population",
    )
    .save("medications.pdf", "medications.docx", "medications.rtf", "medications.xlsx")
)
