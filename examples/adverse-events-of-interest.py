"""One adverse event of interest: characteristics, outcome, severity and action

All details of one kind of event, here events of the immune system. The blocks below the first are shown
twice: as a percentage of all subjects, and as a percentage of the subjects with the event. `percent_of="any
event"` switches to the second. The heading of each block says what 100% is, so `.texts` removes the notes
that say the same. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
immune = adae[adae["AESI"] == "Immune-mediated"]
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P", total=True)

outcomes = [
    "Recovered",
    "Recovering",
    "Recovered with sequelae",
    "Not recovered",
    "Fatal",
]
actions = ["Dose not changed", "Dose reduced", "Drug interrupted", "Drug withdrawn"]
levels = {
    "AEOUT": outcomes,
    "AETOXGR": {f"Grade {grade}": grade for grade in range(1, 6)},
    "AEACN": [*actions, "Not applicable"],
}
characteristics = {
    "Serious": {"AESER": "Y"},
    "Related to study treatment": {"AEREL": "Y"},
    "Led to discontinuation of treatment": {"AEACN": "Drug withdrawn"},
}

blocks = {
    "": safety.counts(immune, flags={"": {}}).stats(
        categories=["Subjects with the event: n (%)", "Number of events: events"]
    ),
}
for words, base in {
    "% of all subjects": "group",
    "% of subjects with the event": "any event",
}.items():
    blocks[f"Event characteristics ({words})"] = safety.counts(
        immune, flags=characteristics, percent_of=base
    )
    for column, name in {
        "AEOUT": "Worst outcome",
        "AETOXGR": "Highest grade",
        "AEACN": "Action taken",
    }.items():
        worst = {} if column == "AEACN" else {"highest": column}
        blocks[f"{name} ({words})"] = safety.counts(
            immune, {column: name}, levels=levels, percent_of=base, **worst
        )
# The heading of each block already says "worst", "highest" and what 100% is.
repeated = [
    "Each subject is counted at the highest level.",
    "Percentages are based on subjects with at least one record in the data.",
]
table = ts.combine(blocks).texts(dict.fromkeys(repeated, "")).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.12", "Immune-mediated adverse events", "Safety population"
)
report.save(
    "adverse-events-of-interest.pdf",
    "adverse-events-of-interest.docx",
    "adverse-events-of-interest.rtf",
)
