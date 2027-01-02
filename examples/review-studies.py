"""Studies in a review

One row per study: the number of tuberculosis cases with and without the vaccine, and the risk ratio. The
counts come from the published articles, and `ts.stat.risk_ratio` calculates the confidence interval.
`add_numbers` puts the finished numbers into the table.
"""

import pandas as pd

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
(
    ts.table(stats_in_columns=True)
    .add_numbers(
        trials,
        rows="study",
        stats={
            "Vaccine, n/N": "{sick_vaccine}/{n_vaccine}",
            "No vaccine, n/N": "{sick_control}/{n_control}",
            "Risk ratio (95% CI)": "{ratio:.2f} ({low:.2f}, {high:.2f})",
        },
    )
    .add_footnote(
        "n/N = subjects with tuberculosis / all subjects. "
        "95% CI: normal approximation on the log scale."
    )
    .theme("journal")
    .title("Table 17", "Trials of a vaccine against tuberculosis")
    .save(
        "review-studies.pdf",
        "review-studies.docx",
        "review-studies.rtf",
        "review-studies.xlsx",
    )
)
