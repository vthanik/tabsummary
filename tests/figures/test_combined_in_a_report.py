"""A combined figure without room on a page of a report: the advice helps."""

import re
import warnings

import pandas as pd
import pytest
import tabreport as tr

import tabsummary as ts
from tabsummary._errors import InputError

ARMS, VISITS = ["Placebo", "Low Dose", "High Dose"], ["Baseline", "Week 8", "Week 16"]
DATA = pd.DataFrame([
    {"arm": arm, "visit": visit, "value": 100 + 7 * i + 3 * j + 2 * k}
    for i, arm in enumerate(ARMS) for j, visit in enumerate(VISITS) for k in range(9)
])  # fmt: skip
BOX = ts.plot.boxplot(DATA, "value", x="visit", by="arm")
BIG = BOX.font(fontsize=20)


def stop(both, tmp_path, paper="landscape"):
    """The message of the report, or "" if it can be saved."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            report = tr.Report(both).page(orientation=paper)
            report.save(tmp_path / "report.pdf")
    except InputError as error:
        return str(error)
    return ""


def followed(said, rows, look, paper):
    """By each piece of advice: what the user has after it."""
    every, out = [f for row in rows for f in row], {}

    def again(each):
        return [every[i : i + each] for i in range(0, len(every), each)]

    if found := re.search(r'\.page\(orientation="(\w+)"\)', said):
        out["page"] = look(ts.plot.combine(rows)), found[1]
    if found := re.search(r"put (\d+) figures? in a row", said):
        out["row"] = look(ts.plot.combine(again(int(found[1])))), paper
    if found := re.search(r"\.font\(fontsize=([\d.]+)\)", said):
        out["font"] = look(ts.plot.combine(rows)).font(fontsize=float(found[1])), paper
    if found := re.search(r"\.layout\((.+?)\)", said):
        words = {k: v if v == "auto" else float(v)
                 for k, v in re.findall(r'(\w+)="?([\w.]+)', found[1])}  # fmt: skip
        out["layout"] = look(ts.plot.combine(rows)).layout(**words), paper
    if found := re.search(r"at most (\d+) figures? in one", said):
        each = int(found[1])
        most = max(map(len, rows))
        out["fewer"] = look(ts.plot.combine(again(most)[: each // most])), paper
    return out


def same(both):
    return both


CASES = {
    "one below the other": ([[BOX]] * 4, same, "landscape", {"page", "row"}),
    "five in a row": ([[BOX] * 5], same, "portrait", {"page", "row"}),
    "large letters": (
        [[BOX, BOX], [BOX]], lambda b: b.font(fontsize=15), "landscape",
        {"page", "font"},
    ),
    "a height of its own": (
        [[BOX] * 4], lambda b: b.font(fontsize=8).layout(width=9, height=2.55),
        "portrait", {"page", "font", "layout"},
    ),
    "far too many": ([[BIG] * 2] * 3, same, "landscape", {"fewer"}),
}  # fmt: skip


@pytest.mark.parametrize("name", CASES)
def test_each_piece_of_advice_helps(name, tmp_path):
    rows, look, paper, expected = CASES[name]
    said = stop(look(ts.plot.combine(rows)), tmp_path, paper)
    assert "on this page of the report" in said
    advice = followed(said, rows, look, paper)
    assert {*advice} >= expected, said
    for word, (both, page) in advice.items():
        assert stop(both, tmp_path, page) == "", (word, said)


def test_a_size_that_the_page_does_not_have_is_not_advised(tmp_path):
    both = ts.plot.combine([[BOX]] * 4)
    assert ".layout(" not in stop(both, tmp_path)
    assert ".layout(" not in stop(both.layout(width=9.0, height=9.0), tmp_path)


def test_widths_of_the_user_are_not_broken_by_the_advice(tmp_path):
    """Another number of figures in a row would need other widths."""
    both = ts.plot.combine([[BOX] * 5], width_ratios=[2, 1, 1, 1, 1])
    said = stop(both, tmp_path, "portrait")
    assert "on this page of the report" in said and "in a row" not in said


def test_every_message_begins_in_one_way(tmp_path):
    """Some lack the width, which is known first, and some only the height."""
    many = [stop(ts.plot.combine([[BOX] * 5]), tmp_path, "portrait"),
            stop(ts.plot.combine([[BOX]] * 4), tmp_path)]  # fmt: skip
    assert [said.split(": ")[0] for said in many] == ["combine()"] * 2


@pytest.mark.parametrize(
    "shares", [{"width_ratios": [1, 1]}, {"height_ratios": [1, 1, 1]}]
)
def test_shares_of_the_user_forbid_another_number_of_figures(shares, tmp_path):
    """They belong to these rows, so the message does not say "at most 2 figures"."""
    rows = [[BIG] * 2] * 3
    assert "Put at most 2 figures" in stop(ts.plot.combine(rows), tmp_path)
    said = stop(ts.plot.combine(rows, **shares), tmp_path)
    assert "on this page of the report" in said
    assert "at most" not in said and "in a row" not in said


def test_the_nearest_number_in_a_row_is_advised(tmp_path):
    """Five in a row: two of them fit too, but three are nearer to what was asked."""
    said = stop(ts.plot.combine([[BOX] * 5]), tmp_path, "portrait")
    fit = [n for n in (1, 2, 3, 4)
           if not stop(ts.plot.combine(rows_of(n)), tmp_path, "portrait")]  # fmt: skip
    assert len(fit) > 1
    assert f"put {max(fit)} figures in a row" in said.replace("Put", "put")


def rows_of(each):
    every = [BOX] * 5
    return [every[i : i + each] for i in range(0, 5, each)]
