import polars as pl

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv")
adsl = adsl.drop_nulls("TRTDURD")  # two patients have no end date
placebo = adsl.filter(pl.col("TRT01A") == "Placebo")
drug = adsl.filter(pl.col("TRT01A") != "Placebo")
days = pl.col("TRTDURD")
controlled = days.clip(upper_bound=84)
periods = pl.concat(
    [
        placebo.with_columns(
            PERIOD=pl.lit("Placebo, controlled period"), DAYS=controlled
        ),
        drug.with_columns(PERIOD=pl.lit("Drug, controlled period"), DAYS=controlled),
        drug.with_columns(PERIOD=pl.lit("Drug, any time"), DAYS=days),
    ]
)
events = adae.join(periods.select("USUBJID", "PERIOD"), on="USUBJID")
late = (pl.col("PERIOD") != "Drug, any time") & (pl.col("ASTDY") > 84)
safety = ts.subject_data(
    periods,
    id="USUBJID",
    by="PERIOD",
    where={"SAFFL": "Y"},
    levels={"PERIOD": list(periods["PERIOD"].unique(maintain_order=True))},
    labels={"AEDECOD": "Preferred term", "DAYS": "days at risk in the period"},
    crossover=True,
)
(
    safety.table(
        events.filter(~late),
        columns="PERIOD",
        stats_in_columns=True,
        where={"TRTEMFL": "Y"},
    )
    .add_rate(
        "AEDECOD",
        count="subjects",
        time="DAYS",
        time_unit="days",
        until="ASTDY",
        per="100 years",
        stats=["n", "years", "{rate:.1f} ({rate ci:.1f})"],
        at_least="8%",
        sort="frequency",
    )
    .title(
        "Table 14.3.1.53",
        "Adverse events per 100 patient-years, controlled period and any time",
        "Safety population",
    )
    .save(
        "adverse-events-rate-periods.pdf",
        "adverse-events-rate-periods.docx",
        "adverse-events-rate-periods.rtf",
        "adverse-events-rate-periods.xlsx",
    )
)
