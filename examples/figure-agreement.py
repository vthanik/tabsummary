"""Figure: Agreement of two devices (Bland-Altman)

The difference of each pair of measurements against their mean, as proposed by Bland and Altman. About 95%
of the differences are expected between the outer lines, the limits of agreement. The data of the 15 people
are simulated.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

arm = [118, 125, 131, 142, 109, 156, 138, 122, 147, 133, 128, 115, 161, 139, 120]
wrist = [121, 122, 137, 145, 108, 165, 141, 121, 155, 134, 133, 113, 169, 146, 119]
pressure = pd.DataFrame({"arm": arm, "wrist": wrist})

figure = ts.plot.bland_altman(
    pressure,
    "wrist",
    "arm",
    labels={"wrist": "Wrist (mmHg)", "arm": "Arm (mmHg)"},
)

tr.Report(figure.theme("journal")).title(
    "Figure 6", "Blood pressure measured at the wrist and at the arm"
).save(
    "figure-agreement.pdf",
    "figure-agreement.docx",
    "figure-agreement.rtf",
    "figure-agreement.xlsx",
)
