"""``label_points=``: the ids beside some points of a figure.

What no test here sees: that a reader finds the point of a name. Look at the pictures.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
import polars as pl
import pytest
from looking import faults, texts

import tabsummary as ts
from tabsummary import InputError

RNG = np.random.default_rng(8)
N = 40
PEOPLE = pd.DataFrame(
    {
        "id": [f"{1001 + i}" for i in range(N)],
        "arm": ["Drug", "Placebo"] * (N // 2),
        "sex": ["F", "F", "M", "M"] * (N // 4),
        "x": RNG.uniform(10, 40, N).round(1),
        "y": RNG.normal(50, 5, N).round(1),
    }
)
PEOPLE.loc[4, "y"] = 95.0  # 1005, Drug, F
PEOPLE.loc[7, "y"] = 5.0  # 1008, Placebo, M
PEOPLE.loc[9, "x"] = None  # 1010 has no point in a scatter plot
LIVER = PEOPLE.assign(x=1.0, y=0.5)
LIVER.loc[[2, 5], ["x", "y"]] = 5.0, 4.0
LIVER = LIVER.melt(["id", "arm", "sex"], ["x", "y"], "test")


def scatter(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.plot.scatter(data, "x", "y", **{"id": "id", "by": "arm", **words})


def shift(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.plot.shift(
        data, "y", **{"baseline": "x", "id": "id", "by": "arm", **words}
    )


def hys(data: Any = LIVER, **words: Any) -> Any:
    return ts.plot.hys_law(
        data, "value", parameter="test", liver="x", bilirubin="y", uln=1,
        **{"id": "id", "by": "arm", **words},
    )  # fmt: skip


def boxes(data: Any = PEOPLE, **words: Any) -> Any:
    return ts.plot.boxplot(data, "y", **{"id": "id", "by": "arm", **words})


def ids(plot: Any) -> list[str]:
    """The ids that are printed in the plot."""
    page = plot._layout_of()
    assert not faults(page)
    found = "; ".join(texts(page, "data_labels")).split("; ")
    return sorted(t for t in found if t.isdigit() and len(t) == 4)


def marks(plot: Any, name: str) -> list[tuple[float, float]]:
    """Where the points with this name are."""
    return [
        (float(m.x[0]), float(m.y[0]))
        for p in plot._spec.panels for m in p.marks
        if m.shape == "text" and name in m.texts
    ]  # fmt: skip


ALL = pytest.mark.parametrize("draw", [scatter, shift, hys, boxes])


# ---- who has a name


def test_the_names_stand_at_their_points() -> None:
    plot = scatter(label_points=["1002", "1005"])
    assert ids(plot) == ["1002", "1005"]
    assert marks(plot, "1005") == [(PEOPLE["x"][4], 95.0)]
    plot = shift(label_points=["1005"])
    assert ids(plot) == ["1005"]
    assert marks(plot, "1005") == [(PEOPLE["x"][4], 95.0)]
    assert ids(hys(label_points=["1005"])) == ["1005"]


def test_possible_cases_have_names_until_a_list_takes_their_place() -> None:
    assert ids(hys()) == ["1003", "1006"]
    assert ids(hys(label_points="1003")) == ["1003"]
    assert ids(hys(label_points=["1001"])) == ["1001"]
    assert ids(hys(label_points=[])) == []


@ALL
def test_one_id_numbers_as_ids_a_column_and_polars(draw: Any) -> None:
    data = LIVER if draw is hys else PEOPLE
    many = {"label_points": ["1005", "1008"]}
    assert ids(draw(**many)) == ["1005", "1008"]
    assert ids(draw(label_points=pd.Series(["1005", "1008"]))) == ["1005", "1008"]
    assert ids(draw(pl.from_pandas(data), **many)) == ["1005", "1008"]
    whole = data.assign(id=[int(v) for v in data["id"]])
    assert ids(draw(whole, label_points=[1005, 1008])) == ["1005", "1008"]


@ALL
def test_the_names_in_panels_without_groups_and_with_the_study(draw: Any) -> None:
    data = LIVER if draw is hys else PEOPLE
    assert ids(draw(label_points=["1005", "1008"], panels="sex")) == ["1005", "1008"]
    assert ids(draw(label_points=["1005", "1008"], by=None)) == ["1005", "1008"]
    study = ts.subject_data(PEOPLE[["id", "arm"]], id="id", by="arm")
    name = {scatter: "scatter", shift: "shift", hys: "hys_law", boxes: "boxplot"}[draw]
    words = {
        "scatter": (["x", "y"], {}), "shift": (["y"], {"baseline": "x"}),
        "boxplot": (["y"], {}), "hys_law": (["value"], {
            "parameter": "test", "liver": "x", "bilirubin": "y", "uln": 1}),
    }[name]  # fmt: skip
    plot = getattr(study.plot, name)(data.drop(columns="arm"), *words[0], **words[1],
                                     label_points=["1005"])  # fmt: skip
    assert ids(plot) == ["1005"]


def test_each_point_of_a_subject_has_the_name() -> None:
    both = pd.concat([PEOPLE.assign(week=0), PEOPLE.assign(week=8, y=PEOPLE["y"] + 9)])
    assert len(marks(scatter(both, label_points=["1005"]), "1005")) == 2
    assert len(marks(scatter(both, label_points=["1005"], panels="week"), "1005")) == 2
    plot = boxes(both, x="week", label_points=["1005", "1008"])
    assert ids(plot) == ["1005", "1005", "1008", "1008"]


def test_two_subjects_at_one_place_share_a_text() -> None:
    same = PEOPLE.assign(x=20.0, y=[30.0, 40.0] * (N // 2))
    assert "1001; 1003" in texts(
        scatter(same, label_points=["1001", "1003"])._layout_of()
    )


def test_names_near_each_other_do_not_cover_each_other() -> None:
    near = PEOPLE.assign(x=20 + RNG.normal(0, 1.5, N), y=30 + RNG.normal(0, 2, N))
    near.loc[0, ["x", "y"]] = 0.0, 0.0
    near.loc[1, ["x", "y"]] = 40.0, 60.0
    plot = scatter(near, label_points=[*near["id"][2:8]])
    page = plot._layout_of()
    assert not faults(page)
    assert len(ids(plot)) == 6
    assert any(s.part == "data_labels" for s in page.strokes)


def test_a_name_does_not_touch_the_axis() -> None:
    near = PEOPLE.assign(
        id="01-701-" + PEOPLE["id"].astype(str),
        x=[3.25, *np.linspace(9, 40, N - 1)],
        y=[20, *np.linspace(0, 40, N - 1)],
    )
    plot = scatter(near, label_points=[near["id"][0]]).x_axis(limits=(0, 40))
    page = plot.layout(width=4)._layout_of()
    [area] = page.plots
    [name] = [t for t in page.texts if t.part == "data_labels"]
    assert name.corners.min(axis=0)[0] > area.left + 1


# ---- box plots


def test_all_outliers_have_names() -> None:
    plot = boxes(label_points="outliers")
    assert set(ids(plot)) >= {"1005", "1008"}
    outside = set()
    for _, own in PEOPLE.groupby("arm"):
        q1, q3 = own["y"].quantile([0.25, 0.75], interpolation="midpoint")
        reach = 1.5 * (q3 - q1)
        outside |= {*own["id"][(own["y"] < q1 - reach) | (own["y"] > q3 + reach)]}
    assert set(ids(plot)) == outside
    plot = boxes(label_points="outliers", whiskers="min, max")
    assert ids(plot) == []
    assert "No value is beyond the whiskers." in plot.notes


CROWD = pd.DataFrame(
    [
        {"id": f"01-70{arm}-10{k}", "arm": arm, "y": float(y)}
        for arm in "12345678"
        for k, y in enumerate([*range(40, 60), 78, 79, 80, 81, 20, 21, 22])
    ]
)


def test_a_line_crosses_another_outlier_only_for_a_chosen_name() -> None:
    chosen = [*CROWD["id"][~CROWD["y"].between(40, 60)]]
    crossed = {}
    for named in (chosen, "outliers"):
        plot = boxes(CROWD, label_points=named)
        page = plot._layout_of()
        [area] = page.plots
        spots = np.concatenate([
            np.transpose(area.at(m.x, m.y)) for m in area.marks if m.part == "outliers"
        ])  # fmt: skip
        crossed[str(named)[:8]] = 0
        for s in page.strokes:
            if s.part == "data_labels":
                line = np.linspace((s.x, s.y), (s.x2, s.y2), 50)
                away = np.hypot(*(line[:, None] - spots).transpose(2, 0, 1)).min(axis=0)
                crossed[str(named)[:8]] += int((away < 3.5).sum())
        lost = [n for n in plot.notes if "not shown for lack of space" in n]
        assert bool(lost) == (named == "outliers")
    assert crossed.pop("outliers") == 0
    assert min(crossed.values()) > 0


def test_the_line_to_a_name_crosses_no_box() -> None:
    plot = boxes(CROWD, label_points=[*CROWD["id"][~CROWD["y"].between(40, 60)]])
    page = plot._layout_of()
    lines = [s for s in page.strokes if s.part == "data_labels"]
    assert lines
    [bars] = page.plots
    boxes_ = [m for m in bars.marks if m.shape == "bars"]
    assert len(boxes_) == 8
    for m in boxes_:
        ends = np.array([np.ravel(bars.at(m.x, m.y)), np.ravel(bars.at(m.x2, m.y2))])
        for s in lines:
            at = np.linspace((s.x, s.y), (s.x2, s.y2), 50)
            inside = (at > ends.min(axis=0)) & (at < ends.max(axis=0))
            assert not inside.all(axis=1).any()


def test_a_value_within_the_whiskers_has_a_name_with_its_point() -> None:
    plot = boxes(label_points=["1001", "1005"])
    assert ids(plot) == ["1005"]
    says = "Not named: 1001, within the whiskers."
    assert says in " ".join(plot.notes)
    shown = plot.points()
    assert ids(shown) == ["1001", "1005"]
    assert says not in " ".join(shown.notes)
    assert ids(boxes(label_points="outliers").points()) == ids(
        boxes(label_points="outliers")
    )


def test_a_name_goes_with_its_symbol() -> None:
    assert ids(boxes(label_points=["1005"]).outliers(visible=False)) == []
    plot = boxes(label_points="outliers").group("Drug", visible=False)
    assert "1005" not in ids(plot)


def test_few_values_without_a_box_can_have_names() -> None:
    few = pd.concat([PEOPLE.head(20), PEOPLE.iloc[20:23].assign(arm="Third")])
    plot = boxes(few, label_points=["1021"])
    assert ids(plot) == ["1021"] == ids(plot.points())
    assert "Not named" not in " ".join(plot.notes)


# ---- looks


@ALL
def test_the_names_look_as_the_texts_at_the_data(draw: Any) -> None:
    plot = draw(label_points=["1005"]).data_labels(fontsize=11, color="red")
    page = plot._layout_of()
    (one,) = [t for t in page.texts if "".join(texts(page)) and t.part == "data_labels"
              and "1005" in str(t.line)]  # fmt: skip
    assert one.font.size == 11
    assert one.font.color == "red"
    assert ids(draw(label_points=["1005"]).data_labels(visible=False)) == []


@pytest.mark.parametrize("draw", [scatter, shift, boxes])
def test_the_looks_of_names_that_nobody_asked_for(draw: Any) -> None:
    with pytest.raises(InputError, match=r"no point has a name\. .*label_points="):
        draw().data_labels(fontsize=11)
    draw(label_points=[]).data_labels(fontsize=11)


@ALL
@pytest.mark.parametrize("width", [3.5, 7])
@pytest.mark.parametrize("size", [5, 12])
def test_no_text_is_cut_or_covered(draw: Any, width: float, size: int) -> None:
    plot = draw(label_points=["1005", "1006", "1008", "1012"])
    assert not faults(plot.layout(width=width).font(fontsize=size)._layout_of())


# ---- what the errors say


@ALL
@pytest.mark.parametrize(
    ("words", "says"),
    [
        ({"label_points": 5}, r"a number is only for volcano\(\).*\[\"5\"\]"),
        ({"label_points": True}, "write a list of ids"),
        ({"label_points": {"1005": "Ann"}}, "write a list of ids"),
        ({"label_points": ["1050"]}, "there is no id '1050'. Did you mean '10"),
        ({"names": ["1005"]}, "Write label_points="),
    ],
)
def test_a_wrong_name_says_what_to_write(draw: Any, words: Any, says: str) -> None:
    with pytest.raises(InputError, match=says):
        draw(**words)


@pytest.mark.parametrize("draw", [scatter, shift, boxes])
def test_names_need_the_column_with_the_ids(draw: Any) -> None:
    with pytest.raises(InputError, match=r"label_points=: .* Write id="):
        draw(id=None, label_points=["1005"])


def test_a_word_near_outliers_and_a_word_of_another_package() -> None:
    with pytest.raises(InputError, match="Did you mean 'outliers'"):
        boxes(label_points="outlier")
    with pytest.raises(InputError, match="label_points= in the call"):
        scatter().points(labels=["1005"])


def test_a_subject_without_a_point_is_a_note() -> None:
    plot = scatter(label_points=["1005", "1010"])
    assert ids(plot) == ["1005"]
    assert "Not named: 1010, who has no point in this figure." in plot.notes
    assert (
        "Not named: 1010, who has no point in this figure."
        in shift(label_points=["1010"]).notes
    )
