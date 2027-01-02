import polars as pl
import tabreport as tr

import tabsummary as ts

trials = pl.read_csv("data/vaccine.csv")

ratios = [
    ts.stat.risk_ratio(
        [one["sick_vaccine"], one["sick_control"]], [one["n_vaccine"], one["n_control"]]
    )
    for one in trials.iter_rows(named=True)
]
trials = trials.with_columns(
    study=pl.format("{}, {}", "study", "year"),
    ratio=pl.Series([one.estimate for one in ratios]),
    low=pl.Series([one.conf_low for one in ratios]),
    high=pl.Series([one.conf_high for one in ratios]),
    people=pl.col("n_vaccine") + pl.col("n_control"),
)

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
