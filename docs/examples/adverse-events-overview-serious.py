"""Overview of adverse events, with serious events in their own block

Two blocks: all adverse events, and the serious ones. Each `add_part` starts a block with a heading, and
the `where` of a block holds for all of its rows. 100% is N, also in the block of the serious events.
The data are simulated.
"""

import pandas as pd

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P")
(
    safety.table(adae, total=True)
    .add_part("Adverse events")
    .add_count(
        rows={
            "Any adverse event": {},
            "Related to study treatment": {"AEREL": "Y"},
            "Leading to discontinuation of treatment": {"AEACN": "Drug withdrawn"},
            "Leading to dose reduction": {"AEACN": "Dose reduced"},
            "Leading to dose interruption": {"AEACN": "Drug interrupted"},
            "Medically attended": {"MEDATT": "Y"},
        }
    )
    .add_part("Serious adverse events", where={"AESER": "Y"})
    .add_count(
        rows={
            "Any serious adverse event": {},
            "Related to study treatment": {"AEREL": "Y"},
            "Fatal": {"AEOUT": "Fatal"},
            "Fatal and related to study treatment": {"AEOUT": "Fatal", "AEREL": "Y"},
        }
    )
    .title("Table 14.3.1.1", "Overview of adverse events", "Safety population")
    .save(
        "adverse-events-overview-serious.pdf",
        "adverse-events-overview-serious.docx",
        "adverse-events-overview-serious.rtf",
        "adverse-events-overview-serious.xlsx",
    )
)
