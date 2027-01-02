"""Medical history

The conditions are listed below their class, the most frequent first. A patient who had a condition twice is
counted once, and 100% is all patients of the treatment. `at_least="10%"` prints the conditions that 10% or more
had in at least one treatment.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
admh = pd.read_csv("data/admh.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(admh, labels={"MHBODSYS": "Class", "MHDECOD": "Condition"})
    .add_count(rows="Any condition")
    .add_count("MHDECOD", inside="MHBODSYS", at_least="10%", sort=ts.FREQUENCY)
    .title("Table 14.1.6", "Medical history", "Safety population")
    .save(
        "medical-history.pdf",
        "medical-history.docx",
        "medical-history.rtf",
        "medical-history.xlsx",
    )
)
