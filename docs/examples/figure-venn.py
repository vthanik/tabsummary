"""Figure: Two adverse events in the same patient

Each patient is counted once, in exactly one area of the diagram. Patients with neither event are counted
outside the circles.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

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

(
    tr.Report(figure)
    .title("Figure 14.3.1.4", "Patients with itching and redness", "Safety population")
    .save("figure-venn.pdf", "figure-venn.docx", "figure-venn.rtf", "figure-venn.xlsx")
)
