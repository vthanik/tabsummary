"""Figure: Forest plot of a review

One square per study, larger for larger studies. The results are those of the table of studies.
"""

import pandas as pd
import tabreport as tr

import tabsummary as ts

trials = pd.read_csv("data/vaccine.csv")

ratios = [
    ts.stat.risk_ratio(
        [one.sick_vaccine, one.sick_control], [one.n_vaccine, one.n_control]
    )
    for one in trials.itertuples()
]
trials["study"] += ", " + trials["year"].astype(str)
trials["ratio"] = [one.estimate for one in ratios]
trials["low"] = [one.conf_low for one in ratios]
trials["high"] = [one.conf_high for one in ratios]
trials["people"] = trials["n_vaccine"] + trials["n_control"]

figure = ts.plot.forest(
    trials,
    label="study",
    estimate="ratio",
    conf_low="low",
    conf_high="high",
    weight="people",
    measure="Risk ratio",
    favors=("Vaccine better", "No vaccine better"),
    labels={"people": "participants"},
)

(
    tr.Report(figure.theme("journal"))
    .title("Figure 7", "Risk of tuberculosis with and without the vaccine")
    .save(
        "figure-review.pdf",
        "figure-review.docx",
        "figure-review.rtf",
        "figure-review.xlsx",
    )
)
