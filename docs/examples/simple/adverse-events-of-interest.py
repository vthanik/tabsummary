import pandas as pd

import tabsummary as ts

# The data: one row for each subject in adsl, one row for each event in adae
adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P")

# The order of the rows. The last outcome is the worst one.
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

# The first two rows: subjects and events
table = (
    safety.table(
        adae,
        where={"AESI": "Immune-mediated"},
        total=True,
        levels={"AEOUT": outcomes, "AETOXGR": grades, "AEACN": actions},
        labels={"AEOUT": "Worst outcome", "AETOXGR": "Highest grade"},
    )
    .add_count(label="Subjects with the event")
    .add_count(label="Number of events", stats="events")
)

# Percentages of all subjects
table = (
    table.add_part("Event characteristics (% of all subjects)")
    .add_count(label="Serious", where={"AESER": "Y"})
    .add_count(label="Related to study treatment", where={"AEREL": "Y"})
    .add_count(
        label="Led to discontinuation of treatment",
        where={"AEACN": "Drug withdrawn"},
    )
    .add_part("Worst outcome (% of all subjects)", per_subject={"AEOUT": outcomes})
    .add_count("AEOUT", label="")
    .add_part("Highest grade (% of all subjects)", per_subject={"AETOXGR": "highest"})
    .add_count("AETOXGR", label="")
    .add_part("Action taken (% of all subjects)")
    .add_count("AEACN", label="")
)

# The same four blocks, as percentages of the subjects with the event
table = (
    table.add_part("Event characteristics (% of subjects with the event)")
    .add_count(label="Serious", where={"AESER": "Y"}, percent_of="with a record")
    .add_count(
        label="Related to study treatment",
        where={"AEREL": "Y"},
        percent_of="with a record",
    )
    .add_count(
        label="Led to discontinuation of treatment",
        where={"AEACN": "Drug withdrawn"},
        percent_of="with a record",
    )
    .add_part(
        "Worst outcome (% of subjects with the event)", per_subject={"AEOUT": outcomes}
    )
    .add_count("AEOUT", label="", percent_of="with a record")
    .add_part(
        "Highest grade (% of subjects with the event)",
        per_subject={"AETOXGR": "highest"},
    )
    .add_count("AETOXGR", label="", percent_of="with a record")
    .add_part("Action taken (% of subjects with the event)")
    .add_count("AEACN", label="", percent_of="with a record")
)

# The headings of the blocks say what 100% is, so the note about it is removed.
table = table.texts({"Where 100 % is not N, it is the subjects with a record.": ""})

table = table.title(
    "Table 14.3.1.12", "Immune-mediated adverse events", "Safety population"
)
table.save(
    "adverse-events-of-interest.pdf",
    "adverse-events-of-interest.docx",
    "adverse-events-of-interest.rtf",
    "adverse-events-of-interest.xlsx",
)
