"""Demographics and baseline characteristics

Who took part, for each treatment and together. The rows follow the usual table of a trial:
`n (missing)` shows gaps at once.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

table = safety.summary(
    {
        "AGE": "Age (years)",
        "AGEGR1": "Age group",
        "SEX": "Sex",
        "RACE": "Race",
        "BMIBL": "Body mass index",
    },
    levels={
        "AGEGR1": {"18 to 64": "18-64", "Older than 64": ">64"},
        "SEX": {"Female": "F", "Male": "M"},
    },
).stats(["n (missing)", "mean (sd)", "median", "min, max"])

report = tr.Report(table).title(
    "Table 14.1.5", "Demographics and baseline characteristics", "Safety population"
)
report.save("demographics.pdf", "demographics.docx", "demographics.rtf")
