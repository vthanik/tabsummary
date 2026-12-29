"""Fonts, colors and borders

`.page()` sets the appearance of the whole table. `.style()` changes only the rows, columns or headings
that you name.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

table = safety.counts(
    adae,
    where={"TRTEMFL": "Y"},
    flags={
        "Any adverse event": {},
        "Related to study drug": {"AEREL": ["PROBABLE", "POSSIBLE", None]},
        "Severe": {"AESEV": "SEVERE"},
        "Serious": {"AESER": "Y"},
    },
)

report = (
    tr.Report(table)
    .title("Table 14.3.1.15", "Overview of adverse events", "Safety population")
    .page(font="Arial", font_size=10, lines="grid")
    .style(part="header", color="white", background="navy")
    .style(rows={"label": "Any adverse event"}, bold=True)
    .style(rows={"label": "Serious"}, columns="Low Dose", color="firebrick")
    .style(columns="Total", background="#F2F2F2", border_left="1pt double navy")
)
report.save("fonts-borders.pdf", "fonts-borders.docx", "fonts-borders.rtf")
