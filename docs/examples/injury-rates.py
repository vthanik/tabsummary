"""Incidence rates of injuries

Handball players get more injuries than the others. The rate takes the time of exposure into account: the
number of injuries divided by the hours of sport. `add_rate` calculates it with its confidence interval.
`count="events"` counts every injury of a player, and not only the first one.
"""

import pandas as pd

import tabsummary as ts

players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv")
season = ts.subject_data(players, id="player", by="sport")
(
    season.table(injuries)
    .add_rate(
        rows="Injuries",
        count="events",
        time="hours",
        time_unit="hours",
        per="1000 hours",
        stats=["events", "rate (ci)"],
    )
    .theme("journal")
    .title("Table 10", "Injuries per 1,000 hours of sport")
    .save(
        "injury-rates.pdf", "injury-rates.docx", "injury-rates.rtf", "injury-rates.xlsx"
    )
)
