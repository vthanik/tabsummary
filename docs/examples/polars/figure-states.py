import polars as pl
import tabreport as tr

import tabsummary as ts

adsl = pl.read_csv("data/cancer_adsl.csv")
adtte = pl.read_csv("data/cancer_adtte.csv")

last = (
    adtte.filter(pl.col("PARAMCD") == "OS")
    .join(adsl.select("USUBJID", "TRTDURM"), on="USUBJID")
    .with_columns(pl.col("AVAL").clip(upper_bound=24))
)
stop = pl.col("TRTDURM").clip(upper_bound=pl.col("AVAL"))
dead = last.filter(pl.col("CNSR") == 0)
periods = pl.concat(
    [
        last.with_columns(state=pl.lit("On treatment"), start=pl.lit(0.0), end=stop),
        last.with_columns(
            state=pl.lit("Off treatment"), start=stop, end=pl.col("AVAL")
        ),
        dead.with_columns(state=pl.lit("Dead"), start=pl.col("AVAL"), end=pl.lit(24.0)),
    ]
)
periods = periods.filter(pl.col("start") < pl.col("end"))

efficacy = ts.subject_data(adsl, id="USUBJID", by="TRT01P")
figure = efficacy.plot.states(
    periods,
    "state",
    start="start",
    end="end",
    time_unit="months",
)

(
    tr.Report(figure)
    .title("Figure 14.1.2.3", "Treatment status over time", "All randomized subjects")
    .save(
        "figure-states.pdf",
        "figure-states.docx",
        "figure-states.rtf",
        "figure-states.xlsx",
    )
)
