"""The first of the two tables, all events, step by step."""

import pandas as pd
import tabreport as tr

import tabsummary as ts

injections = pd.read_csv("data/inj_doses.csv")  # one row for each injection
events = pd.read_csv("data/inj_events.csv")  # one row for each event
events = events.merge(injections[["INJID", "TRT01A"]])

# First block: injections. GRADE is the highest grade after each one, 0 without an event.
worst = events.groupby("INJID", as_index=False).agg(GRADE=("AETOXGR", "max"))
after = injections[["INJID"]].merge(worst, how="left").fillna({"GRADE": 0})
each_injection = ts.subject_data(injections, id="INJID", by="TRT01A")
first = each_injection.counts(
    after,
    flags={
        "Any event": {"GRADE": ">=1"},
        "Highest: grade 1": {"GRADE": 1},
        "Highest: grade 2": {"GRADE": 2},
        "Highest: grade 3": {"GRADE": 3},
    },
    top_rows={"Number of injections": "n"},
)

# The other blocks: events. A column shown as numbers and as categories is needed twice.
events["DAYS"] = events["DURATION"]
events["START"] = events["ONSET"]
each_event = ts.subject_data(events, id="EVENTID", by="TRT01A")
number = each_event.summary(flags={"Number of events": {}}).stats(categories="n")
kinds = each_event.summary(
    flags={
        "Related to treatment": {"AEREL": "Y"},
        "Leading to discontinuation of treatment": {"STOPPED": "Y"},
    }
)
details = each_event.summary(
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
        "AETOXGR": {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3},
        "START": {"1 to 7": "<=7", "8 to 14": ">=8, <=14", "More than 14": ">14"},
        "DAYS": {"1 to 7": "<=7", "8 to 30": ">=8, <=30", "More than 30": ">30"},
    },
    missing="Not known",
    percent_of="group",
)

table = ts.combine(
    {
        "Injections and highest grade (% of injections)": first,
        "Events (% of events)": ts.combine([number, kinds]),
        "": details,
    }
)
# The headings of the blocks say what the numbers are, so the rows need no "n (%)".
table = table.show_n(False).texts({", n (%)": "", ", n": ""}).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.31",
    "Injection site events: injections and events",
    "Safety population",
)
report.save("injection-events.pdf")
