"""Footnotes, marks and symbols

A footnote attached to a cell or heading gets a mark, which is also printed there. The source of the data
comes first and the explanation of the abbreviations last. `tr.markdown` sets the 2 of kg/m² as a
superscript. Other symbols, such as ≥, are typed directly.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
safety = ts.subject_data(
    adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"}, total=True
)

table = safety.summary(
    {"AGE": "Age (years)", "BMIBL": "Body mass index", "TRTDURD": "Days on treatment"},
    flags={"Age ≥ 75 years": {"AGE": ">=75"}},
).stats(["n", "mean (sd)", "median", "min, max"])

report = (
    tr.Report(table)
    .title(
        "Table 14.1.10", "Baseline characteristics and exposure", "Safety population"
    )
    .footnote("Source: ADSL.", position="first")
    .footnote(
        tr.markdown("Weight divided by the square of the height, in kg/m^2^."),
        rows={"label": "Body mass index"},
    )
    .footnote(
        "Includes 12 patients who were randomized to the high dose.", columns="Low Dose"
    )
)
report.save("footnotes.pdf", "footnotes.docx", "footnotes.rtf")
