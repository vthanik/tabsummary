import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P", total=True)

# The events of each row
serious = adae[adae["AESER"] == "Y"]
related = serious[serious["AEREL"] == "Y"]
fatal = serious[serious["AEOUT"] == "Fatal"]
related_fatal = fatal[fatal["AEREL"] == "Y"]

# Put them below each other. ROW says to which row an event belongs.
events = pd.concat(
    [
        serious.assign(ROW="Number of subjects with serious events"),
        serious.assign(ROW="Number of serious events"),
        related.assign(ROW="Number of related serious events"),
        fatal.assign(ROW="Number of fatal serious events"),
        related_fatal.assign(ROW="Number of related fatal serious events"),
    ]
)
order = [
    "Number of subjects with serious events",
    "Number of serious events",
    "Number of related serious events",
    "Number of fatal serious events",
    "Number of related fatal serious events",
]

any_event = safety.counts(events, {"ROW": "Row"}, levels={"ROW": order})
each_term = safety.counts(
    events, {"ROW": "Row"}, levels={"ROW": order}, within=["AEBODSYS", "AEDECOD"]
)
table = ts.combine({"Any serious adverse event": any_event, "": each_term})

# All rows show the number of events. Only the first shows subjects.
table = table.stats(categories="events")
table = table.stats({"ROW": {"Number of subjects with serious events": "n (%)"}})
table = table.headings("row", names=["System organ class, preferred term"])
table = table.blank_lines()

report = tr.Report(table).title(
    "Table 14.3.2.2",
    "Serious adverse events by system organ class and preferred term",
    "Safety population",
)
report.save("serious-adverse-events.pdf")
