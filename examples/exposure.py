"""Extent of exposure

Days on treatment in numbers, and the patients who were treated for at least 8, 16 and 24 weeks. Each entry
of `rows` is the text of a row and its condition. 100% is all patients of the treatment, also those without
a known duration.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(labels={"TRTDURD": "Days on treatment"})
    .add_summary("TRTDURD", stats=["n", "mean (sd)", "median (q1, q3)", "min, max"])
    .add_count(
        rows={
            "At least 8 weeks": {"TRTDURD": ">=56"},
            "At least 16 weeks": {"TRTDURD": ">=112"},
            "At least 24 weeks": {"TRTDURD": ">=168"},
        }
    )
    .title("Table 14.1.8", "Extent of exposure", "Safety population")
    .save("exposure.pdf", "exposure.docx", "exposure.rtf", "exposure.xlsx")
)
