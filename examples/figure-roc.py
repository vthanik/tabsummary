"""Figure: ROC curves of two blood values

A good test runs close to the upper left corner. The area under the curve (AUC) is 1 for a perfect
test and 0.5 for a coin.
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

report = tr.figure(figure).title("Figure 5", "Two values that tell cirrhosis")
report.save("figure-roc.pdf", "figure-roc.docx", "figure-roc.rtf")
