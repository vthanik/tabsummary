"""Marked laboratory abnormalities

The number of patients with liver tests far above the normal range. ULN is the upper limit of normal.
`n/N` shows the patients above the limit and all patients with a value after baseline.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = (
    safety.counts(
        adlbhy,
        within="PARAM",
        percent_of="PARAM",
        flags={
            "Above 1.5 x ULN": {"R2ANRHI": ">1.5"},
            "Above 2 x ULN": {"R2ANRHI": ">2"},
            "Above 3 x ULN": {"R2ANRHI": ">3"},
            "Above 5 x ULN": {"R2ANRHI": ">5"},
        },
        labels={"PARAM": "test"},
    )
    .stats(categories="n/N")
    .abbreviations({"ULN": "upper limit of normal"})
)

report = tr.Report(table).title(
    "Table 14.3.4.4", "Marked laboratory abnormalities", "Safety population"
)
report.save("lab-marked.pdf", "lab-marked.docx", "lab-marked.rtf")
