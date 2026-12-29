"""Your own notes, marks and symbols

A note with a place gets a mark, and the mark is printed there too. `tr.markdown` raises the 2 of
kg/m². Other symbols, such as ≥, are typed as they are.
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
    .title("Table 14.1.10", "Patients and treatment", "Safety population")
    .footnote("SD, standard deviation.")
    .footnote(
        tr.markdown("Weight divided by the square of the height, in kg/m^2^."),
        rows={"label": "Body mass index"},
    )
    .footnote("Twelve of them were planned for the high dose.", columns="Low Dose")
)
report.save("footnotes.pdf", "footnotes.docx", "footnotes.rtf")
