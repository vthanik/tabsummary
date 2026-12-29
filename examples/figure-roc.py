"""Figure: ROC curves of two laboratory values

The curve of an accurate test runs close to the upper left corner. The area under the curve (AUC) is 1 for
perfect discrimination and 0.5 for no discrimination.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

liver = pd.read_csv("data/liver.csv")

figure = ts.plot.roc(
    liver,
    ["bilirubin", "copper"],
    event={"stage": 4},
    labels={"bilirubin": "Bilirubin", "copper": "Copper in urine"},
)

report = tr.figure(figure).title(
    "Figure 5", "Discrimination of two laboratory values for cirrhosis"
)
report.save("figure-roc.pdf", "figure-roc.docx", "figure-roc.rtf")
