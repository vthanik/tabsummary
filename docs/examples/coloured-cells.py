"""Cells colored by value

Percentages of 20 or more are highlighted. `.numbers` contains every percentage as a number, and `.gt()`
returns a `great_tables` object that you can style cell by cell.
"""

import pandas as pd
import tabular_report as tr
from great_tables import loc, style

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

table = safety.counts(
    adae, {"AEDECOD": "Preferred term"}, where={"TRTEMFL": "Y"}, at_least="10%"
)

numbers = table.numbers
numbers = numbers[numbers["statistic"] == "percent"]
percent = numbers.pivot(index="level", columns="group", values="value")
terms = list(table.frame["label"])

colored = table.gt()
for arm in ["Placebo", "Low Dose", "High Dose"]:
    high = [i for i, term in enumerate(terms) if percent.loc[term, arm] >= 20]
    colored = colored.tab_style(
        [style.fill("#F6C9C0"), style.text(weight="bold")],
        loc.body(columns=arm, rows=high),
    )

colored = colored.tab_source_note("Colored: 20% of the group or more.")

report = tr.Report(colored).title(
    "Table 14.3.1.14", "Frequent adverse events", "Safety population"
)
report.save("coloured-cells.pdf", "coloured-cells.docx", "coloured-cells.rtf")
