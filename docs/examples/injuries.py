"""Injuries by sport

A player can have many injuries, and counts once in a line. `out_of=` is the list of all
players: without it nobody knows how many had no injury.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv")

table = ts.counts(
    injuries,
    {"body_part": "Injured part"},
    by="sport",
    id="player",
    out_of=players,
    top_rows={"Any injury": "any", "Number of injuries": "events"},
)

report = tr.Report(table).title("Table 9", "Injuries in one season")
report.save("injuries.pdf", "injuries.docx", "injuries.rtf")
