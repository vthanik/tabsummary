"""Subject disposition

How many subjects completed the study, and why the others stopped, the most frequent reason first. 100% is
all subjects of the treatment. The reasons are counted with `where`, because only subjects who stopped early
have one.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
stopped = {"EOSSTT": "DISCONTINUED"}
(
    safety.table()
    .add_count(rows={"Completed": {"EOSSTT": "COMPLETED"}, "Discontinued": stopped})
    .add_part("Reason for discontinuation")
    .add_count("DCSREAS", label="", where=stopped, sort="frequency")
    .title("Table 14.1.2", "Disposition of patients", "Safety population")
    .save("disposition.pdf", "disposition.docx", "disposition.rtf", "disposition.xlsx")
)
