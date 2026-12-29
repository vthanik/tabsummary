"""Figure: Two adverse events in the same patient

Each patient is counted once, in the part of the circles where he or she belongs. Patients with
neither adverse event stand outside.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

adsl = pd.read_csv("data/adsl.csv")
adae = pd.read_csv("data/adae.csv")
safety = ts.subject_data(adsl, id="USUBJID", by="TRT01A", where={"SAFFL": "Y"})

figure = safety.plot.venn(
    adae,
    {
        "Itching": {"AEDECOD": ["Pruritus", "Application site pruritus"]},
        "Redness": {"AEDECOD": ["Erythema", "Application site erythema"]},
    },
    where={"TRTEMFL": "Y"},
)

report = tr.figure(figure).title(
    "Figure 14.3.1.4", "Patients with itching and redness", "Safety population"
)
report.save("figure-venn.pdf", "figure-venn.docx", "figure-venn.rtf")
