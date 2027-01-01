"""A table without events

No patient died more than 30 days after the last dose. The study report still needs the table, so the row
`Any death` prints 0 for each treatment. The second step would list the causes of death. It adds no row as long
as nobody died.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
late = {"DTHFL": "Y", "LDDTHELD": ">30"}
(
    safety.table(labels={"DTHCAUS": "Cause of death"})
    .add_count(label="Any death", where=late)
    .add_count("DTHCAUS", where=late)
    .title(
        "Table 14.3.1.12",
        "Deaths more than 30 days after the last dose",
        "Safety population",
    )
    .save("no-data.pdf", "no-data.docx", "no-data.rtf", "no-data.xlsx")
)
