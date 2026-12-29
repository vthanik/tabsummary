"""Figure: Combinations of adverse events

Each column is one combination, with a dot for each adverse event in it. The bar above counts the
patients who had exactly this combination. With four or more sets, circles are hard to read.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.upset(
    adae,
    {
        "Itching": {"AEDECOD": ["Pruritus", "Application site pruritus"]},
        "Redness": {"AEDECOD": ["Erythema", "Application site erythema"]},
        "Rash": {"AEDECOD": "Rash"},
        "Dizziness": {"AEDECOD": "Dizziness"},
        "Nausea": {"AEDECOD": "Nausea"},
    },
    where={"TRTEMFL": "Y"},
    most=12,
)

report = tr.figure(figure).title(
    "Figure 14.3.1.5", "Combinations of adverse events", "Safety population"
)
report.save("figure-upset.pdf", "figure-upset.docx", "figure-upset.rtf")
