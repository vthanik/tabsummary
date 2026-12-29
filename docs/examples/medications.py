"""Concomitant medications

Medicines by class and name. A patient who takes two medicines of one class counts once in the line
of the class.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adcm = pd.read_csv("data/adcm.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adcm,
    {"CMCLAS": "Class", "CMDECOD": "Medicine"},
    top_rows={"Any other medicine": "any"},
    at_least=3,
)

report = tr.Report(table).title(
    "Table 14.1.7",
    "Concomitant medications, taken by 3 patients or more in one group",
    "Safety population",
)
report.save("medications.pdf", "medications.docx", "medications.rtf")
