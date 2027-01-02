import polars as pl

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
)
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
