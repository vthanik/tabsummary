"""Injection site events: each injection and each event

The first block counts injections, with the highest grade after each one. The other blocks count events, and
100% are all events. The number of an injection or an event takes the place of the subject in `id`. The data
are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")  # one row for each injection
events = pd.read_csv("data/inj_events.csv")  # one row for each event
events = events.merge(injections[["INJID", "TRT01A"]])
grades = {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3}


def table_of(events):
    worst = events.groupby("INJID")["AETOXGR"].max().rename("GRADE").reset_index()
    each_injection = ts.subject_data(injections, id="INJID", by="TRT01A")
    after = each_injection.counts(
        injections[["INJID"]].merge(worst, how="left").fillna({"GRADE": 0}),
        flags={
            "Any event": {"GRADE": ">=1"},
            **{
                f"Highest: {name.lower()}": {"GRADE": grade}
                for name, grade in grades.items()
            },
        },
        top_rows={"Number of injections": "n"},
    )
    each = ts.subject_data(
        events.assign(DAYS=events["DURATION"], START=events["ONSET"]),
        id="EVENTID",
        by="TRT01A",
    )
    kinds = each.summary(
        flags={
            "Related to treatment": {"AEREL": "Y"},
            "Leading to discontinuation of treatment": {"STOPPED": "Y"},
        }
    )
    details = each.summary(
        {
            "AEOUT": "Outcome (% of events)",
            "AETOXGR": "Grade (% of events)",
            "START": "Start after the injection, days (% of events)",
            "ONSET": "Start after the injection (days)",
            "DAYS": "Duration, days (% of events)",
            "DURATION": "Duration (days)",
        },
        levels={
            "AEOUT": ["Recovered", "Recovering", "Not recovered"],
            "AETOXGR": grades,
            "START": {"1 to 7": "<=7", "8 to 14": ">=8, <=14", "More than 14": ">14"},
            "DAYS": {"1 to 7": "<=7", "8 to 30": ">=8, <=30", "More than 30": ">30"},
        },
        missing="Not known",
        percent_of="group",
    )
    return (
        ts.combine(
            {
                "Injections and highest grade (% of injections)": after,
                "Events (% of events)": ts.combine(
                    [
                        each.summary(flags={"Number of events": {}}).stats(
                            categories="n"
                        ),
                        kinds,
                    ]
                ),
                "": details,
            }
        )
        .show_n(False)
        .texts(
            {
                ", n (%)": "",
                ", n": "",
            }
        )
        .blank_lines()
    )


table = table_of(events)
reports = [
    tr.Report(table).title(
        "Table 14.3.1.31",
        "Injection site events: injections and events",
        "Safety population",
    ),
    tr.Report(table_of(events[events["AEDECOD"] == "Injection site erythema"])).title(
        "Table 14.3.1.32",
        "Injection site erythema: injections and events",
        "Safety population",
    ),
]
tr.save(
    reports, "injection-events.pdf", "injection-events.docx", "injection-events.rtf"
)
