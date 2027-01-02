"""Marked laboratory abnormalities

The number of patients with liver tests far above the normal range. ULN is the upper limit of normal. `n/N`
shows the patients above the limit and all patients with a value of this test after baseline.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adlbhy = pd.read_csv("data/adlbhy.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
# R2ANRHI is the value divided by the upper limit of normal
limits = {f"Above {k} x ULN": {"R2ANRHI": f">{k}"} for k in (1.5, 2, 3, 5)}
(
    safety.table(
        adlbhy, row_groups="PARAM", denominator="with_record", labels={"PARAM": "Test"}
    )
    .add_count(rows=limits, stats="n/N")
    .add_footnote({"ULN": "upper limit of normal"})
    .title("Table 14.3.4.4", "Marked laboratory abnormalities", "Safety population")
    .save("lab-marked.pdf", "lab-marked.docx", "lab-marked.rtf", "lab-marked.xlsx")
)
