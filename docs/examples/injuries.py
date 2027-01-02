"""Injuries by sport

A player can have several injuries, but each row counts the player once. 100% is all players of the sport,
also those without an injury, because `subject_data` gets the list of all players.
"""

import pandas as pd

import tabsummary as ts

players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv")
team = ts.subject_data(players, id="player", by="sport")
(
    team.table(injuries)
    .add_count(rows="Any injury")
    .add_count(rows="Injuries", stats="events")
    .add_count("body_part", label="Injured part", sort=ts.FREQUENCY)
    .theme("journal")
    .title("Table 9", "Injuries in one season")
    .save("injuries.pdf", "injuries.docx", "injuries.rtf", "injuries.xlsx")
)
