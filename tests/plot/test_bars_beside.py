"""Bars side by side and divided, rows of numbers below bars, other intervals."""

from __future__ import annotations

from typing import Any

import pandas as pd
import pytest
from reading import check_readable, drawn, texts, words

import tabular_summary as ts
from tabular_summary import InputError
from tabular_summary.stat import shares

ARMS = ["Placebo", "Drug"]
VISITS = ["Baseline", "Week 4", "Week 8"]
PEOPLE = pd.DataFrame({"id": range(40), "arm": [ARMS[i % 2] for i in range(40)]})
PEOPLE["sex"] = ["F" if i % 5 < 2 else "M" for i in range(40)]
STAY = pd.DataFrame(
    [
        {
            "id": i, "visit": visit,
            "result": "With result" if (i + k) % 4 else "Missing result",
        }
        for i in range(40)
        for k, visit in enumerate(VISITS)
        if i % 7 >= 2 * k
    ]
)  # fmt: skip


def bars(**more: Any) -> Any:
    said: dict[str, Any] = {
        "id": "id", "by": "arm", "out_of": PEOPLE, "stack": "result", "beside": True,
        "levels": {"visit": VISITS, "arm": ARMS,
                   "result": ["With result", "Missing result"]},
        **more,
    }  # fmt: skip
    return ts.plot.bars(STAY, "visit", **said)


def share(arm: str, visit: str, result: str | None = None) -> float:
    rows = STAY.merge(PEOPLE)
    rows = rows[(rows["arm"] == arm) & (rows["visit"] == visit)]
    if result:
        rows = rows[rows["result"] == result]
    return 100 * len(rows) / 20


def test_groups_side_by_side_each_in_parts() -> None:
    plot = bars()
    (ax,) = plot.pages[0].axes
    found = sorted((p.get_x() + p.get_width() / 2, p.get_y(), p.get_height())
                   for p in ax.patches)  # fmt: skip
    expected = []
    for visit in VISITS:
        for arm in ARMS:
            first = share(arm, visit, "With result")
            expected += [(0.0, first), (first, share(arm, visit, "Missing result"))]
    expected = [e for e in expected if e[1]]  # without a subject there is no part
    assert [f[1:] for f in found] == [pytest.approx(e) for e in expected]
    middles = [f[0] for f in found if f[1] == 0]
    assert [round(m) for m in middles] == [0, 0, 1, 1, 2, 2]
    assert middles == sorted(middles) and len(set(middles)) == 6
    table = plot.frame
    assert len(table) == 12 and set(table["part"]) == {"With result", "Missing result"}
    check_readable(plot)


def test_the_legend_has_the_groups_and_the_parts() -> None:
    page = bars().pages[0]
    names = [[e.label for e in s.entries] for s in page.sections]
    assert names == [
        ["Placebo (N = 20)", "Drug (N = 20)"], ["With result", "Missing result"]
    ]  # fmt: skip


def test_the_parts_of_a_group_go_from_its_color_to_white() -> None:
    (ax,) = bars(colors={"Drug": "#AA0000"}).pages[0].axes
    fills = {p.get_facecolor()[:3] for p in ax.patches}
    assert (170 / 255, 0, 0) in fills and (1, 1, 1) in fills
    assert len(fills) == 3


def test_severity_goes_from_light_to_dark() -> None:
    events = STAY.assign(how=["Mild" if i % 3 else "Severe" for i in range(len(STAY))])
    plot = ts.plot.bars(events, "visit", stack="how", beside=True, id="id", by="arm",
                        out_of=PEOPLE)  # fmt: skip
    (ax,) = plot.pages[0].axes
    first = sorted(ax.patches, key=lambda p: (round(p.get_x(), 3), p.get_y()))[:2]
    light = [sum(p.get_facecolor()[:3]) for p in first]
    assert 2 < light[0] < 3 and light[1] < 2


def test_beside_with_panels_and_lying() -> None:
    plot = bars(panels="sex", lying=True)
    assert len(plot.pages[0].axes) == 2
    check_readable(plot)


def test_beside_needs_a_column_in_stack() -> None:
    for stack in (True, False):
        with pytest.raises(InputError, match=r"beside=: divide the bars with stack="):
            bars(stack=stack, stats="percent")


# ---- numbers below


def test_rows_below_the_bars() -> None:
    plot = bars(numbers_below=["n", "n/N", "n (%)"])
    shown = words(plot.pages[0])
    whole = sorted(f"{round(share(a, v) / 5)}/20" for v in VISITS for a in ARMS)
    assert sorted(t for t in shown if t.endswith("/20")) == whole
    for visit in VISITS:
        for arm in ARMS:
            n = round(share(arm, visit) / 5)
            assert f"{n} ({5 * n:.1f})".replace("100.0", "100") in shown
    assert {"Number of subjects", "n/N", "n (%)"} <= {*shown}
    check_readable(plot)


def test_each_number_stands_below_its_category() -> None:
    plot = bars(numbers_below="n/N", stack=False, beside=False)
    page = plot.pages[0]
    drawn(page)
    at = {t.get_text(): t.xy[0] for t in texts(page) if "/20" in t.get_text()}
    for place, visit in enumerate(VISITS):
        assert at[f"{round(share('Drug', visit) / 5)}/20"] == place


def test_one_group_has_one_row_for_each_number() -> None:
    plot = bars(by=None, numbers_below={"n": "Subjects"}, stack=False, beside=False)
    assert "Subjects" in words(plot.pages[0])
    check_readable(plot)


def test_rows_below_turned_names() -> None:
    long = {v: f"A very long name of the visit {v}" for v in VISITS}
    data = pd.concat(
        [STAY.assign(visit=STAY["visit"].map(long) + f" {k}") for k in range(4)]
    )
    plot = ts.plot.bars(data, "visit", id="id", by="arm", out_of=PEOPLE,
                        numbers_below="n", panels="sex")  # fmt: skip
    check_readable(plot)


@pytest.mark.parametrize(
    ("more", "says"),
    [
        ({"lying": True}, "numbers_below=: the rows stand below upright bars"),
        ({"numbers_below": "mean (sd)"}, "'mean .sd.' does not fit here"),
        ({"stack": True, "beside": False}, "numbers_below=: with stack=True"),
        ({"size": (2.2, 4), "numbers_below": "n/N (%)"}, "no room"),
    ],
)
def test_what_does_not_fit(more: dict[str, Any], says: str) -> None:
    with pytest.raises(InputError, match=says):
        bars(**{"numbers_below": "n", **more})


# ---- the interval


@pytest.mark.parametrize("method", ["exact", "wald", "wilson"])
def test_the_interval_is_the_one_of_the_tables(method: str) -> None:
    plot = bars(stack=False, beside=False, stats="percent (ci)", percent_ci=method)
    (ax,) = plot.pages[0].axes
    lines = [m.get_ydata() for m in ax.lines if m.get_gid() == "interval"]
    n = round(share("Placebo", "Week 4") / 5)
    right = shares.proportion(n, 20, method)
    assert right.conf_low is not None and right.conf_high is not None
    place = 0 if method == "wald" else 2  # Wald has no interval for 100%
    limits = [100 * right.conf_low, 100 * right.conf_high]
    assert [*lines[place]] == pytest.approx(limits)
    name = shares.SHARE_INTERVALS[method][0]
    assert any(f"({name})" in note for note in plot.notes)


def test_percent_ci_needs_an_interval() -> None:
    with pytest.raises(InputError, match=r'percent_ci= needs stats="percent .ci."'):
        bars(stack=False, beside=False, percent_ci="exact")
    with pytest.raises(InputError, match=r"percent_ci: write|percent_ci"):
        bars(stack=False, beside=False, stats="percent (ci)", percent_ci="exat")
