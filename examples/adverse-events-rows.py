"""Adverse events: subjects and events in separate rows

Two rows below each preferred term: the number of subjects with the event, and the number of events. A name
before the colon in `.stats()` is the label of the row.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

shown = adae[(adae["TRTEMFL"] == "Y") & (adae["AESER"] == "N")]
subjects = shown.groupby("AEDECOD")["USUBJID"].nunique()
how = {
    "where": {"AEDECOD": [*subjects[subjects >= 15].index]},
    "flags": {"": {}},
}
table = (
    ts.combine(
        {
            "Any of these events": safety.counts(shown, **how),
            "": safety.counts(shown, within=["AEBODSYS", "AEDECOD"], **how),
        }
    )
    .stats(categories=["Number of subjects: n (%)", "Number of events: events"])
    .headings("row", names=["System organ class, preferred term"])
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.3",
    "Non-serious adverse events in at least 15 patients",
    "Safety population",
)
report.save(
    "adverse-events-rows.pdf", "adverse-events-rows.docx", "adverse-events-rows.rtf"
)
