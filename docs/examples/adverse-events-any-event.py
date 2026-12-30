"""Adverse events by class and term, with a row for any event in each class

The class is a heading without numbers. The first row below it, `Any event`, counts the subjects with at
least one event of the class. `within` makes the heading, and `top_rows` adds the row.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

treated = adae[adae["TRTEMFL"] == "Y"]  # events that started under treatment
table = (
    ts.combine(
        [
            safety.counts(treated, flags={"Any event": {}}),
            safety.counts(
                treated,
                {"AEDECOD": "Preferred term"},
                within="AEBODSYS",
                at_least="5%",
                top_rows={"Any event": "any"},
            ),
        ]
    )
    .texts(
        {
            "Rows with at least 5% in any group are shown.": (
                "Preferred terms with at least 5% in any group are shown."
            )
        }
    )
    .blank_lines()
)

report = tr.Report(table).title(
    "Table 14.3.1.2",
    "Adverse events by system organ class and preferred term",
    "Safety population",
)
report.save(
    "adverse-events-any-event.pdf",
    "adverse-events-any-event.docx",
    "adverse-events-any-event.rtf",
)
