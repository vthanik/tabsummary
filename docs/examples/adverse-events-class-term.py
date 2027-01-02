"""Adverse events by system organ class and preferred term

The patients with each adverse event, the most frequent first. 100% is N. `at_least="5%"` prints the
terms that at least 5% of the patients of one treatment had. The row of a class counts all of its
events, also those of terms that are not shown.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})
(
    safety.table(
        adae,
        where={"TRTEMFL": "Y"},
        labels={"AEBODSYS": "System organ class", "AEDECOD": "Preferred term"},
    )
    .add_count(rows="Any adverse event")
    .add_count("AEDECOD", inside="AEBODSYS", at_least="5%", sort=ts.FREQUENCY)
    .title(
        "Table 14.3.1.2",
        "Adverse events in at least 5% of patients in any group",
        "Safety population",
    )
    .save(
        "adverse-events-class-term.pdf",
        "adverse-events-class-term.docx",
        "adverse-events-class-term.rtf",
        "adverse-events-class-term.xlsx",
    )
)
