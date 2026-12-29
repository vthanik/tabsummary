"""Figure: Agreement of two devices (Bland-Altman)

The difference of each pair against its mean, as Bland and Altman proposed. The outer lines hold 95%
of all differences. The 15 people are made up.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

pressure = pd.DataFrame(
    {
        "arm": [
            118,
            125,
            131,
            142,
            109,
            156,
            138,
            122,
            147,
            133,
            128,
            115,
            161,
            139,
            120,
        ],
        "wrist": [
            121,
            122,
            137,
            145,
            108,
            165,
            141,
            121,
            155,
            134,
            133,
            113,
            169,
            146,
            119,
        ],
    }
)

figure = ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    labels={"wrist": "Wrist", "arm": "Arm"},
    x_axis={"label": "Mean of both devices (mmHg)"},
    y_axis={"label": "Wrist minus arm (mmHg)"},
)

report = tr.figure(figure).title(
    "Figure 6", "Blood pressure on the wrist and on the arm"
)
report.save("figure-agreement.pdf", "figure-agreement.docx", "figure-agreement.rtf")
