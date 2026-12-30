"""Serious adverse events: subjects, events, related and fatal

Five rows for each preferred term: the subjects with a serious event, then the number of events, of related
events, of fatal events, and of fatal events that are related. Only the first row counts subjects, so only
this row has a percentage. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P", total=True)

serious = adae[adae["AESER"] == "Y"]
related = serious["AEREL"] == "Y"
fatal = serious["AEOUT"] == "Fatal"
rows = {
    "Number of subjects with serious events": serious,
    "Number of serious events": serious,
    "Number of related serious events": serious[related],
    "Number of fatal serious events": serious[fatal],
    "Number of related fatal serious events": serious[related & fatal],
}
# One copy of the events for each of the five rows. ROW says to which row a copy belongs.
events = pd.concat([part.assign(ROW=name) for name, part in rows.items()])


def five_rows(**where):
    return safety.counts(events, {"ROW": "Row"}, levels={"ROW": list(rows)}, **where)


table = (
    ts.combine(
        {
            "Any serious adverse event": five_rows(),
            "": five_rows(within=["AEBODSYS", "AEDECOD"]),
        }
    )
    .stats(categories="events")
    .stats({"ROW": {"Number of subjects with serious events": "n (%)"}})
    .headings("row", names=["System organ class, preferred term"])
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.2.2",
    "Serious adverse events by system organ class and preferred term",
    "Safety population",
)
report.save(
    "serious-adverse-events.pdf",
    "serious-adverse-events.docx",
    "serious-adverse-events.rtf",
)
