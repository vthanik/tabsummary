"""Figure: Combinations of adverse events

Each column is one combination, with a dot for each adverse event it includes. The bar above shows the
number of patients with exactly this combination. For four or more sets, this plot is easier to read than
a Venn diagram.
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
