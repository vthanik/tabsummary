"""One adverse event of interest: characteristics, outcome, severity and action

All details of one kind of event, here events of the immune system. The blocks below the first one are
shown twice: first 100% is all subjects, then 100% is the subjects with the event, as the headings say.
The worst outcome and the highest grade count each subject once. A subject can have several actions. The
data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P")
outcomes = [
    "Recovered",
    "Recovering",
    "Recovered with sequelae",
    "Not recovered",
    "Fatal",
]
actions = [
    "Dose not changed",
    "Dose reduced",
    "Drug interrupted",
    "Drug withdrawn",
    "Not applicable",
]
grades = {f"Grade {grade}": grade for grade in range(1, 6)}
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
for words, base in {
    "% of all subjects": "N",
    "% of subjects with the event": "with a record",
}.items():
    table = (
        table.add_part(f"Event characteristics ({words})")
        .add_count(
            rows={
                "Serious": {"AESER": "Y"},
                "Related to study treatment": {"AEREL": "Y"},
                "Led to discontinuation of treatment": {"AEACN": "Drug withdrawn"},
            },
            percent_of=base,
        )
        .add_part(f"Worst outcome ({words})", per_subject={"AEOUT": outcomes})
        .add_count("AEOUT", percent_of=base, label="")
        .add_part(f"Highest grade ({words})", per_subject={"AETOXGR": "highest"})
        .add_count("AETOXGR", percent_of=base, label="")
        .add_part(f"Action taken ({words})")
        .add_count("AEACN", percent_of=base, label="")
    )
# The headings of the blocks say what 100% is, so the note about it is removed.
table.texts({"Where 100 % is not N, it is the subjects with a record.": ""}).title(
    "Table 14.3.1.12", "Immune-mediated adverse events", "Safety population"
).save(
    "adverse-events-of-interest.pdf",
    "adverse-events-of-interest.docx",
    "adverse-events-of-interest.rtf",
    "adverse-events-of-interest.xlsx",
)
