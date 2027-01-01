"""The minimum and the maximum stand in the data, so they are printed as they are."""

import pandas as pd

import tabsummary as ts


def test_the_minimum_is_not_rounded_below_the_data():
    data = pd.DataFrame({"id": range(40), "arm": "A"})
    data["weight"] = [70.0] * 19 + [82.0] * 19 + [59.5, 91.5]
    table = ts.table(data, id="id", columns="arm")
    printed = str(table.add_summary("weight", stats=["mean (sd)", "min, max"]))
    assert "59.5, 91.5" in printed
    # By hand: (19 * 70 + 19 * 82 + 59.5 + 91.5) / 40 = 75.975
    assert "76.0 (" in printed


def test_converted_numbers_stay_short():
    data = pd.DataFrame({"id": range(3), "arm": "A"})
    data["calcium"] = [2.28441, 2.34566, 2.10022]
    table = ts.table(data, id="id", columns="arm")
    assert "2.10, 2.35" in str(table.add_summary("calcium", stats="min, max"))
