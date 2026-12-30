import pandas as pd
import tabreport as tr

import tabsummary as ts

# The data: one row for each subject in adsl, one row for each event in adae
adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
immune = adae[adae["AESI"] == "Immune-mediated"]
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P", total=True)

# The order of the rows
outcomes = [
    "Recovered",
    "Recovering",
    "Recovered with sequelae",
    "Not recovered",
    "Fatal",
]
grades = {"Grade 1": 1, "Grade 2": 2, "Grade 3": 3, "Grade 4": 4, "Grade 5": 5}
actions = [
    "Dose not changed",
    "Dose reduced",
    "Drug interrupted",
    "Drug withdrawn",
    "Not applicable",
]
characteristics = {
    "Serious": {"AESER": "Y"},
    "Related to study treatment": {"AEREL": "Y"},
    "Led to discontinuation of treatment": {"AEACN": "Drug withdrawn"},
}

# First block: subjects and events
first = safety.counts(immune, flags={"": {}}).stats(
    categories=["Subjects with the event: n (%)", "Number of events: events"]
)

# Percentages of all subjects
events = safety.counts(immune, flags=characteristics)
outcome = safety.counts(
    immune,
    {"AEOUT": "Worst outcome"},
    levels={"AEOUT": outcomes},
    highest="AEOUT",
)
grade = safety.counts(
    immune,
    {"AETOXGR": "Highest grade"},
    levels={"AETOXGR": grades},
    highest="AETOXGR",
)
action = safety.counts(immune, {"AEACN": "Action taken"}, levels={"AEACN": actions})

# The same four tables, as percentages of the subjects with the event
events_2 = safety.counts(immune, flags=characteristics, percent_of="any event")
outcome_2 = safety.counts(
    immune,
    {"AEOUT": "Worst outcome"},
    levels={"AEOUT": outcomes},
    highest="AEOUT",
    percent_of="any event",
)
grade_2 = safety.counts(
    immune,
    {"AETOXGR": "Highest grade"},
    levels={"AETOXGR": grades},
    highest="AETOXGR",
    percent_of="any event",
)
action_2 = safety.counts(
    immune,
    {"AEACN": "Action taken"},
    levels={"AEACN": actions},
    percent_of="any event",
)

# Put the tables below each other. The names are the headings.
table = ts.combine(
    {
        "": first,
        "Event characteristics (% of all subjects)": events,
        "Worst outcome (% of all subjects)": outcome,
        "Highest grade (% of all subjects)": grade,
        "Action taken (% of all subjects)": action,
        "Event characteristics (% of subjects with the event)": events_2,
        "Worst outcome (% of subjects with the event)": outcome_2,
        "Highest grade (% of subjects with the event)": grade_2,
        "Action taken (% of subjects with the event)": action_2,
    }
)

# The headings already say what these two notes say, so the notes are removed.
table = table.texts(
    {
        "Each subject is counted at the highest level.": "",
        "Percentages are based on subjects with at least one record in the data.": "",
    }
).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.12", "Immune-mediated adverse events", "Safety population"
)
report.save("adverse-events-of-interest.pdf")
