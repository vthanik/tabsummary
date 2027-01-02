"""Figure: ROC curves of two laboratory values

The curve of an accurate test runs close to the upper left corner. The area under the curve (AUC) is 1 for
perfect discrimination and 0.5 for no discrimination.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

liver = pd.read_csv("data/liver.csv")

figure = ts.plot.roc(
    liver,
    ["bilirubin", "copper"],
    event={"stage": 4},
    labels={"bilirubin": "Bilirubin", "copper": "Copper in urine"},
)

(
    tr.Report(figure.theme("journal"))
    .title("Figure 5", "Discrimination of two laboratory values for cirrhosis")
    .save("figure-roc.pdf", "figure-roc.docx", "figure-roc.rtf", "figure-roc.xlsx")
)
