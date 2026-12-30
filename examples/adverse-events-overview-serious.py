"""Overview of adverse events, with serious events in their own block

Two blocks: all adverse events, and serious adverse events. In `flags`, the rows of a block stand inside its
first row, and `.blank_lines()` puts an empty line between the blocks. The data are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/cancer_adsl.csv")
adae = pd.read_csv("data/cancer_adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01P", total=True)

related = {"AEREL": "Y"}
fatal = {"AEOUT": "Fatal"}
table = safety.counts(
    adae,
    flags={
        "Any adverse event": {
            "Related to study treatment": related,
            "Leading to discontinuation of treatment": {"AEACN": "Drug withdrawn"},
            "Leading to dose reduction": {"AEACN": "Dose reduced"},
            "Leading to dose interruption": {"AEACN": "Drug interrupted"},
            "Medically attended": {"MEDATT": "Y"},
        },
        "Any serious adverse event": {
            "AESER": "Y",
            "Related to study treatment": related,
            "Fatal": fatal,
            "Fatal and related to study treatment": {**fatal, **related},
        },
    },
).blank_lines()

report = tr.Report(table).title(
    "Table 14.3.1.1", "Overview of adverse events", "Safety population"
)
report.save(
    "adverse-events-overview-serious.pdf",
    "adverse-events-overview-serious.docx",
    "adverse-events-overview-serious.rtf",
)
