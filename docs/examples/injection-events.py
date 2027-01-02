"""Injection site events: each injection and each event

The first block counts injections, each at the highest grade after it, and 100% is all injections. The
second block counts events, and 100% is all events. `id` says what is counted: `INJID` in `subject_data`, and
`EVENTID` in the steps of the second block. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")  # one row for each injection
events = pd.read_csv("data/inj_events.csv")  # one row for each event
note = "Injections and highest grade: each subject is counted at the highest level."
each_injection = ts.subject_data(
    injections,
    id="INJID",
    by="TRT01A",
    levels={
        "AEOUT": ["Recovered", "Recovering", "Not recovered"],
        "AETOXGR": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3},
        "ONSET": {"1 to 7": "<=7", "8 to 14": ">=8, <=14", "More than 14": ">14"},
        "DURATION": {
            "1 to 7": "<=7",
            "8 to 30": ">=8, <=30",
            "More than 30": ">30",
            "Not known": None,
        },
    },
    labels={
        "AEOUT": "Outcome",
        "AETOXGR": "Grade",
        "ONSET": "Start after the injection (days)",
        "DURATION": "Duration (days)",
    },
)

erythema = events[events["AEDECOD"] == "Injection site erythema"]
both = {
    "Table 14.3.1.31": ("Injection site events: injections and events", events),
    "Table 14.3.1.32": ("Injection site erythema: injections and events", erythema),
}
tables = []
for number, (title, records) in both.items():
    table = each_injection.table(records)
    tables.append(
        ts.concat(
            {
                "Injections and highest grade": table.add_count(
                    rows={
                        "Any event": {},
                        "Grade 1": {"AETOXGR": 1},
                        "Grade 2": {"AETOXGR": 2},
                        "Grade 3": {"AETOXGR": 3},
                    },
                    per_subject={"AETOXGR": "highest"},
                ),
                # here each event counts
                "Events": table.add_count(
                    id="EVENTID",
                    rows={
                        "Related to treatment": {"AEREL": "Y"},
                        "Leading to discontinuation": {"STOPPED": "Y"},
                    },
                )
                .add_count("AEOUT", "AETOXGR", "ONSET", id="EVENTID")
                .add_summary("ONSET", id="EVENTID")
                .add_count("DURATION", id="EVENTID")
                .add_summary("DURATION", id="EVENTID"),
            }
        )
        .replace_text({note: "Each injection is counted at the highest level."})
        .title(number, title, "Safety population")
    )
tr.Report(tables).save(
    "injection-events.pdf",
    "injection-events.docx",
    "injection-events.rtf",
    "injection-events.xlsx",
)
