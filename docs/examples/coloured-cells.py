"""Cells colored by value

Percentages of 20 or more are bold and colored. `.cells(when={"percent": ">=20"})` chooses the cells by
their number before it is rounded. The colors are the same in all four files. 100% is N.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(adae, where={"TRTEMFL": "Y"}, labels={"AEDECOD": "Preferred term"})
    .add_count("AEDECOD", at_least="10%", sort=ts.FREQUENCY)
    .cells(when={"percent": ">=20"}, bold=True, background="#F6C9C0")
    .add_footnote("Colored: 20% of the group or more.")
    .title("Table 14.3.1.14", "Frequent adverse events", "Safety population")
    .save(
        "coloured-cells.pdf",
        "coloured-cells.docx",
        "coloured-cells.rtf",
        "coloured-cells.xlsx",
    )
)
