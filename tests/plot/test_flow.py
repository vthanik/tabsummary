"""The flow diagram: what stands in the boxes is counted again, straight in pandas."""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from matplotlib.patches import Rectangle
from reading import check_readable, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.plot.flow import flow

sys.path.insert(0, str(Path(__file__).parents[1] / "tables"))
from pilot import pilot


def study(n: int = 60, groups: int = 2, seed: int = 1) -> pd.DataFrame:
    """Made-up subjects whose stages fit together."""
    rng = np.random.default_rng(seed)
    arms = [f"Group {i + 1}" for i in range(groups)]
    out = pd.DataFrame({"id": np.arange(1, n + 1)})
    inside = rng.random(n) < 0.8
    inside[:groups] = True
    out["arm"] = np.where(inside, rng.choice(arms, n), None)
    out.loc[: groups - 1, "arm"] = arms
    out["out"] = np.where(inside, None, rng.choice(["Declined", "Too ill"], n))
    out["got"] = np.where(inside, rng.choice(["Y", "N"], n, p=[0.9, 0.1]), "N")
    out["why_not"] = np.where(inside & (out["got"] == "N"), "Changed mind", None)
    left = inside & (rng.random(n) < 0.5)
    reasons = rng.choice(["Lost", "Side effect", "Own wish", "Other"], n)
    out["end"] = np.where(left, reasons, None)
    out["used"] = np.where(inside & (rng.random(n) < 0.8), "Y", "N")
    return out


def all_words(data: pd.DataFrame, **more: Any) -> Any:
    return flow(
        data, by="arm", id="id", excluded="out", received={"got": "Y"},
        not_received="why_not", lost={"end": "Lost"}, stopped="end",
        analyzed={"used": "Y"}, **more,
    )  # fmt: skip


def frames(figure: Any) -> list[Rectangle]:
    """The frames of the boxes. The strips with the stages have no edge."""
    found = [p for p in figure.axes.patches if isinstance(p, Rectangle)]
    return [p for p in found if p.get_edgecolor()[3]]


def boxes(figure: Any) -> list[list[str]]:
    """The lines of each box, from top to bottom, found by where they stand."""
    ax = figure.axes
    texts = [t for t in ax.texts if t.get_rotation() == 0]
    out = []
    for frame in frames(figure):
        x0, y0 = frame.get_xy()
        x1, y1 = x0 + frame.get_width(), y0 + frame.get_height()
        own = [
            t
            for t in texts
            if x0 < t.get_position()[0] < x1 and y0 < t.get_position()[1] < y1
        ]
        own.sort(key=lambda t: -t.get_position()[1])
        joined = " ".join(t.get_text() for t in own).replace("\N{NO-BREAK SPACE}", " ")
        out.append([p.strip() for p in re.findall(r".*?\(n = \d+\)", joined)])
    return out


def number(line: str) -> tuple[str, int]:
    text, n = re.fullmatch(r"(.*) \(n = (\d+)\)", line).groups()
    return text, int(n)


def expected(data: pd.DataFrame) -> list[dict[str, int]]:
    """The boxes, counted without the package."""
    inside = data[data["arm"].notna()]
    away = data[data["arm"].isna()]
    out = [
        {"Assessed for eligibility": len(data)},
        {"Excluded": len(away), **away["out"].value_counts().to_dict()},
        {"Randomized": len(inside)},
    ]
    arms = [g for _, g in inside.groupby("arm")]
    for g in arms:
        no = g[g["got"] == "N"]
        out.append(
            {f"Allocated to {g['arm'].iloc[0]}": len(g),
             "Received it": len(g) - len(no), "Did not receive it": len(no),
             **no["why_not"].value_counts().to_dict()}
        )  # fmt: skip
    for g in arms:
        stopped = g[g["end"].notna() & (g["end"] != "Lost")]
        out.append(
            {"Lost to follow-up": int((g["end"] == "Lost").sum()),
             "Stopped treatment": len(stopped),
             **stopped["end"].value_counts().to_dict()}
        )  # fmt: skip
    for g in arms:
        used = int((g["used"] == "Y").sum())
        out.append({"Analyzed": used, "Left out of the analysis": len(g) - used})
    return out


@pytest.mark.filterwarnings("ignore:.*never holds")  # nobody was lost
@settings(max_examples=12, deadline=None)
@given(st.integers(1, 9999), st.integers(1, 4), st.integers(8, 200))
def test_every_box_holds_what_pandas_counts(seed: int, groups: int, n: int) -> None:
    data = study(n, groups, seed)
    have = [dict(map(number, lines)) for lines in boxes(all_words(data))]
    assert sorted(map(str, map(sorted, map(dict.items, have)))) == sorted(
        map(str, map(sorted, map(dict.items, expected(data))))
    )


def test_the_box_of_a_group_stands_in_its_column() -> None:
    data = study(150, 3)
    found = frames(all_words(data))
    centers = [round(p.get_x() + p.get_width() / 2, 3) for p in found[3:]]
    assert centers[:3] == centers[3:6] == centers[6:9] == sorted(centers[:3])
    trunk = found[2].get_x() + found[2].get_width() / 2
    assert centers[4] == pytest.approx(trunk, abs=0.01)
    lines = boxes(all_words(data))
    for i, arm in enumerate(["Group 1", "Group 2", "Group 3"]):
        g = data[data["arm"] == arm]
        assert lines[3 + i][0] == f"Allocated to {arm} (n = {len(g)})"
        assert number(lines[6 + i][0])[1] == (g["end"] == "Lost").sum()
        assert number(lines[9 + i][0])[1] == (g["used"] == "Y").sum()


def test_the_counts_add_up_from_stage_to_stage() -> None:
    rows = all_words(study(300, 3)).frame.set_index(["step", "group", "reason"])[
        "subjects"
    ]
    rows = rows.sort_index()
    assert rows["Assessed for eligibility", "", ""] == (
        rows["Excluded", "", ""] + rows["Randomized", "", ""]
    )
    arms = ["Group 1", "Group 2", "Group 3"]
    assert sum(rows["Allocated", a, ""] for a in arms) == rows["Randomized", "", ""]
    for a in arms:
        n = rows["Allocated", a, ""]
        assert rows["Received it", a, ""] + rows["Did not receive it", a, ""] == n
        assert rows["Analyzed", a, ""] + rows["Left out of the analysis", a, ""] == n
        stopped = rows["Stopped treatment", a]
        assert stopped[""] == stopped.drop("").sum()


def test_the_pilot_study() -> None:
    adsl = pilot("adsl")
    plot = flow(
        adsl, by="TRT01P", id="USUBJID", assessed=306, excluded={"Screen failure": 52},
        lost={"DCREASCD": "Lost to Follow-up"},
        stopped={"value": "DCREASCD", "where": {"DISCONFL": "Y"}},
        analyzed={"Efficacy": {"EFFFL": "Y"}, "Safety": {"SAFFL": "Y"}},
    )  # fmt: skip
    # The clinical study report: 58, 25 and 27 completed. Efficacy: 79, 81, 74.
    lines = boxes(plot)
    done = [
        n - number(box[0])[1] - number(box[1])[1]
        for n, box in zip((86, 84, 84), lines[6:9], strict=True)
    ]
    completed = adsl[adsl["DCREASCD"] == "Completed"].groupby("TRT01PN").size()
    assert done == list(completed) and sum(done) == 110
    assert [box[0] for box in lines[9:]] == [
        f"Efficacy (n = {n})" for n in (79, 81, 74)
    ]
    assert lines[1] == ["Excluded (n = 52)", "Screen failure (n = 52)"]
    check_readable(plot)


def test_the_shortest_call_and_the_start_of_the_study() -> None:
    data = study()
    plot = flow(data[["id", "arm"]][data["arm"].notna()], by="arm")
    assert [b[0].split(" (")[0] for b in boxes(plot)] == [
        "Randomized", "Allocated to Group 1", "Allocated to Group 2",
    ]  # fmt: skip
    away = int(data["arm"].isna().sum())
    lines = boxes(flow(data, by="arm"))
    assert lines[0] == ["Assessed for eligibility (n = 60)"]
    assert lines[1] == [f"Excluded (n = {away})"]


def test_a_group_of_screen_failures_is_no_group() -> None:
    data = study()
    data["arm"] = data["arm"].fillna("Screen failure")
    plot = flow(data, by="arm", excluded={"arm": "Screen failure"})
    assert len(boxes(plot)) == 5
    assert "Screen failure" not in " ".join(words(plot.figure))


def test_a_missing_reason_is_said() -> None:
    data = study()
    data.loc[data["out"].eq("Declined").idxmax(), "out"] = None
    lines = boxes(flow(data, by="arm", excluded="out"))[1]
    assert lines[-1] == "Reason not recorded (n = 1)"
    assert number(lines[0])[1] == sum(number(x)[1] for x in lines[1:])


def test_reasons_from_another_table() -> None:
    data = study()
    ends = data[["id", "end"]].dropna().assign(what="end of treatment")
    ends = pd.concat([ends, ends.assign(what="end of study", end="x")])
    said = {"data": ends, "value": "end", "where": {"what": "end of treatment"}}
    one = flow(data, by="arm", id="id", stopped=said)
    assert boxes(one) == boxes(flow(data, by="arm", id="id", stopped="end"))


def test_from_subject_data_and_polars() -> None:
    data = study()
    subjects = ts.subject_data(data, id="id", by="arm")
    options = {"stopped": "end", "analyzed": {"used": "Y"}}
    first = flow(data, by="arm", id="id", **options)
    assert boxes(flow(out_of=subjects, **options)) == boxes(first)
    other = flow(pl.from_pandas(data), by="arm", id="id", **options)
    assert boxes(other) == boxes(first)
    assert isinstance(other.frame, pl.DataFrame)


@pytest.mark.parametrize(
    ("change", "options", "says"),
    [
        ({}, {"assessed": 61}, "61 assessed, but"),
        ({}, {"assessed": 12}, "12 assessed, but"),
        ({}, {"excluded": {"Declined": 3}}, "already hold"),
        ({"out": "Declined"}, {"excluded": "out"}, "but also in excluded="),
        ({}, {"analyzed": {"id": ">0"}}, "is in analyzed=, but in no group"),
        ({}, {"analyzed": {"used": "Y"}, "left_out": {"id": ">0"}}, "was analyzed"),
        ({}, {"received": {"got": "Y"}, "not_received": {"id": ">0"}}, "received the"),
        ({}, {"stopped": {"B": {"id": 3}, "C": {"id": 3}}}, "two reasons"),
        ({}, {"levels": {"arm": ["Group 1"]}}, "'Group 2' are in no group"),
        ({}, {"levels": {"end": ["Lost"]}, "stopped": "end"}, "Name all reasons"),
        ({}, {"stopped": "ends"}, "Did you mean 'end'"),
        ({}, {"stopped": 3}, "write a column, or who it was"),
        ({}, {"stopped": {}}, "is empty"),
        ({}, {"received": "got"}, "write who it was"),
        ({}, {"texts": {"Randomised": "x"}}, "Did you mean 'Randomized (n = 47)'"),
        ({}, {"colors": {}}, "has no meaning"),
        ({}, {"size": (7, 1)}, "needs a height"),
        ({}, {"assessed": "60"}, "write a number"),
    ],
)  # fmt: skip
def test_what_does_not_fit_stops_with_help(
    change: Any, options: Any, says: str
) -> None:
    with pytest.raises(InputError, match=re.escape(says)):
        flow(study().assign(**change), **{"by": "arm", "id": "id", **options})


def test_groups_are_needed() -> None:
    with pytest.raises(InputError, match='by="group"'):
        flow(study())


def test_lost_subjects_from_two_columns_are_counted_once() -> None:
    data = study()
    data["gone"] = np.where(data["end"].isin(["Lost", "Other"]), "Y", None)
    plot = flow(data, by="arm", id="id", lost={"gone": "Y"}, stopped="end")
    n = int(data["gone"].notna().sum())
    assert f"{n} subjects lost to follow-up are not counted again" in plot.notes[0]
    assert sum(number(b[0])[1] + number(b[1])[1] for b in boxes(plot)[-2:]) == (
        data["end"].notna().sum()
    )


@pytest.mark.parametrize("groups", [1, 2, 3, 5, 8])
def test_it_can_be_read(groups: int) -> None:
    data = study(90, groups)
    long = "A very long name of a treatment with vandetanibhydrochloridemonohydrate"
    data["arm"] = data["arm"].replace("Group 1", long)
    data["end"] = data["end"].replace(
        "Own wish", "Withdrawal by the subject because of personal reasons and distance"
    )
    plot = all_words(data)
    check_readable(plot)
    for frame, lines in zip(frames(plot), boxes(plot), strict=True):
        assert lines and frame.get_width() > 60
    assert not [t for t in words(plot.figure) if t.endswith(("(n", "="))]


def test_one_subject_and_own_words() -> None:
    one = pd.DataFrame({"arm": ["A"], "ok": ["Y"]})
    texts = {"Randomized": "Randomised", "Analyzed": "Analysed", "Analysis": "End"}
    plot = flow(one, by="arm", analyzed={"ok": "Y"}, texts=texts)
    seen = words(plot.figure)
    assert "Randomised (n = 1)" in seen and "Analysed (n = 1)" in seen and "End" in seen
    assert plot.alt == "Flow of 1 subject: 1 randomized (A 1)"


def test_the_names_of_low_stages_are_whole() -> None:
    data = study(60, 3)
    for more in (
        {},
        {"stopped": {"end": "Lost"}},
        {"excluded": "out", "stopped": {"end": "Lost"}, "analyzed": {"used": "Y"}},
        {"stopped": {"end": "Lost"}, "size": (7.2, 3.5)},
    ):
        own = data if "excluded" in more else data[data["arm"].notna()]
        plot = flow(own, by="arm", id="id", **more)
        check_readable(plot)
        assert {"Enrollment", "Allocation"} <= set(words(plot.figure))


def test_the_numbers_go_from_stage_to_stage() -> None:
    steps = all_words(study()).numbers["step"].drop_duplicates().tolist()
    assert steps == [
        "Assessed for eligibility", "Excluded", "Randomized", "Allocated",
        "Received it", "Did not receive it", "Lost to follow-up", "Stopped treatment",
        "Analyzed", "Left out of the analysis",
    ]  # fmt: skip
