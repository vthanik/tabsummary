"""Incidence rates of injuries

Handball players train for more hours than the others, so they are exposed for longer. The rate accounts
for this: the number of injuries divided by the hours of exposure. `ts.stat.rate` calculates
the rate with its confidence interval, and `ts.from_numbers` creates the table.
"""

import pandas as pd
import tabular_report as tr

import tabular_summary as ts

players = pd.read_csv("data/players.csv")
injuries = pd.read_csv("data/injuries.csv").merge(players[["player", "sport"]])

rows = []
for sport, some in players.groupby("sport"):
    count = int((injuries["sport"] == sport).sum())
    hours = some["hours"].sum()
    rate = ts.stat.rate(count, hours, per=1000)
    rows.append((sport, count, hours, rate.estimate, rate.conf_low, rate.conf_high))
numbers = pd.DataFrame(rows, columns=["sport", "count", "hours", "rate", "low", "high"])

table = ts.from_numbers(numbers, rows="sport").stats(
    [
        "Injuries: {count:.0f}",
        "Hours: {hours:.0f}",
        "Rate (95% CI): {rate:.2f} ({low:.2f}, {high:.2f})",
    ]
)

report = tr.Report(table).title("Table 10", "Injuries per 1,000 hours of sport")
report.save("injury-rates.pdf", "injury-rates.docx", "injury-rates.rtf")
