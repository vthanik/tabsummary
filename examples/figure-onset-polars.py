import polars as pl
import tabreport as tr

import tabsummary as ts

adsl = pl.read_csv("data/adsl.csv")
adae = pl.read_csv("data/adae.csv")
pruritus = adae.filter(pl.col("TRTEMFL") == "Y", pl.col("AEDECOD") == "Pruritus")
first = pruritus.group_by("USUBJID").agg(ONSET=pl.col("ASTDY").min())
had = pl.col("ONSET").is_not_null()
adsl = adsl.join(first, on="USUBJID", how="left").with_columns(
    EVENT=pl.when(had).then(pl.lit("Y")).otherwise(pl.lit("N")),
    DAYS=pl.col("ONSET").fill_null(pl.col("TRTDURD")),
)
safety = ts.subject_data(
    adsl,
    id="USUBJID",
    by="TRT01A",
    where={"SAFFL": "Y"},
    labels={"TRT01A": "Treatment"},
)

figure = (
    safety.plot.survival(
        time="DAYS", event={"EVENT": "Y"}, curve="events", time_unit="days"
    )
    .error_bars()
    .axis_table("at risk", "events")
    .x_axis(label="Days since the first dose", ticks="every 28", limits=(0, 224))
    .y_axis(label="With pruritus (%)", limits=(0, 80))
)

tr.Report(figure).title(
    "Figure 14.3.1.9", "Time to the first pruritus", "Safety population"
).save("figure-onset.pdf", "figure-onset.docx", "figure-onset.rtf", "figure-onset.xlsx")
