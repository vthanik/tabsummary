"""Concomitant medications

Medications by class and name. A patient who takes two medications of the same class is counted once in the
row of the class.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adcm = pd.read_csv("data/adcm.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adcm,
    {"CMCLAS": "Class", "CMDECOD": "Medication"},
    top_rows={"Any other medication": "any"},
    at_least=3,
)

report = tr.Report(table).title(
    "Table 14.1.7",
    "Concomitant medications taken by at least 3 patients in any group",
    "Safety population",
)
report.save("medications.pdf", "medications.docx", "medications.rtf")
