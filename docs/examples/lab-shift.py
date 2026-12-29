"""Laboratory shift from baseline

The shift from the baseline category to the highest category after baseline. Each row shows the patients in
one baseline category: for example, how many patients with a normal value at baseline had a high value
later.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adlb = pd.read_csv("data/adlb.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

order = {"Low": "LOW", "Normal": "NORMAL", "High": "HIGH"}
table = safety.crosstab(
    adlb,
    rows={"BNRIND": "Baseline"},
    columns={"ANRIND": "Highest value after baseline"},
    within="PARAM",
    where={"PARAMCD": ["ALT", "BILI", "CREAT"], "AVISITN": ">1"},
    highest="ANRIND",
    levels={"BNRIND": order, "ANRIND": order},
)

report = tr.Report(table).title(
    "Table 14.3.4.2", "Shift from baseline to the highest value", "Safety population"
)
report.save("lab-shift.pdf", "lab-shift.docx", "lab-shift.rtf")
