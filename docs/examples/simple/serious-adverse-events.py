import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P")

# The conditions of the four rows with events
events = {
    "Number of serious events": {},
    "Number of related serious events": {"AEREL": "Y"},
    "Number of fatal serious events": {"AEOUT": "Fatal"},
    "Number of related fatal serious events": {"AEREL": "Y", "AEOUT": "Fatal"},
}
table = safety.table(adae, where={"AESER": "Y"}, total=True)

# All terms together
table = table.add_part("Any serious adverse event")
table = table.add_count(label="Number of subjects with serious events")
table = table.add_count(rows=events, stats="events")

# The same rows for each term
table = table.add_part("", sections=["AEBODSYS", "AEDECOD"])
table = table.add_count(label="Number of subjects with serious events")
table = table.add_count(rows=events, stats="events")

table = table.row_labels(heading="System organ class, preferred term")
table = table.title(
    "Table 14.3.2.2",
    "Serious adverse events by system organ class and preferred term",
    "Safety population",
)
table.save(
    "serious-adverse-events.pdf",
    "serious-adverse-events.docx",
    "serious-adverse-events.rtf",
    "serious-adverse-events.xlsx",
)
