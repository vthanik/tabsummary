"""A report prints a page smaller than it is: rows must not run into each other."""

from __future__ import annotations

from functools import partial
from io import BytesIO
from typing import Any

import numpy as np
import pandas as pd
import pytest
from reading import check_readable, texts

import tabular_summary as ts

RNG = np.random.default_rng(3)
PEOPLE = pd.DataFrame(
    {
        "id": range(60),
        "arm": ["Xanomeline Low Dose", "Placebo"] * 30,
        "sex": ["Women", "Men", "Men"] * 20,
        "weeks": RNG.integers(5, 90, 60),
        "change": RNG.normal(-10, 30, 60).round(1),
        "result": RNG.normal(0, 1, 60),
    }
)
CLASSES = {
    "General disorders and administration site conditions": 5,
    "Skin and subcutaneous tissue disorders": 5,
    "Nervous system disorders": 4,
    "Cardiac disorders": 4,
}
EVENTS = pd.DataFrame(
    [
        {"id": i, "class": name, "term": f"{name.split()[0]} event {k}"}
        for i in range(60)
        for name, many in CLASSES.items()
        for k in range(many)
        if RNG.random() < 0.25
    ]
)
ROWS = pd.DataFrame({"name": [f"Subgroup number {i}" for i in range(26)]})
ROWS["hr"] = RNG.uniform(0.4, 1.6, 26)
ROWS["low"], ROWS["high"] = ROWS["hr"] * 0.6, ROWS["hr"] * 1.7


def figures() -> dict[str, Any]:
    trial = ts.subject_data(PEOPLE, id="id", by="arm")
    ends = {"Stopped": {"day": "weeks", "where": {"sex": "Women"}}}
    return {
        "dots": trial.plot.dots(
            EVENTS, "term", heading="class", compare="Placebo", measure="risk ratio"
        ),
        "swimmer": trial.plot.swimmer("weeks", marks=ends, left_columns=["sex"]),
        "forest": ts.plot.forest(
            ROWS, label="name", estimate="hr", low="low", high="high",
            measure="Hazard ratio", favors=("Drug", "Placebo"),
        ),
        "waterfall": trial.plot.waterfall("change", color="sex", panels="arm"),
    }  # fmt: skip


def wide_pages() -> dict[str, Any]:
    """Figures with more rows than a page can hold, or as high as they get."""
    rng = np.random.default_rng(8)
    people = pd.DataFrame({"id": range(90), "weeks": rng.integers(5, 90, 90)})
    people["arm"] = [f"Dose {i % 4}" for i in range(90)]
    for week in range(4):
        people[f"Week {week}"] = rng.choice(["Low", "Normal", "High"], 90)
    events = pd.DataFrame(
        [{"id": i, "term": f"Side effect {k}"} for i in range(90) for k in range(45)
         if rng.random() < 0.3]
    )  # fmt: skip
    trial = ts.subject_data(people, id="id", by="arm")
    weeks = [f"Week {i}" for i in range(4)]
    return {
        "dots": lambda: trial.plot.dots(events, "term"),
        "heatmap": lambda: trial.plot.heatmap(events, "term"),
        "swimmer": lambda: ts.plot.swimmer(people, "weeks", id="id"),
        "swimmer in panels": lambda: trial.plot.swimmer("weeks", panels="arm"),
        "sankey": lambda: trial.plot.sankey(people, weeks),
    }


@pytest.mark.parametrize(
    "name", ["dots", "heatmap", "swimmer", "swimmer in panels", "sankey"]
)
def test_every_page_can_be_read_in_a_report_with_titles_and_footnotes(
    name: str, tmp_path: Any
) -> None:
    import tabular_report as tr

    plot = wide_pages()[name]()
    seen: dict[int, tuple[float, Any]] = {}

    def look(i: int, page: Any) -> None:
        seen[i] = (page.dpi / 100, page.get_size_inches().copy())

    for i, page in enumerate(plot.pages):
        page.hooks = [*page.hooks, partial(look, i, page)]
    report = tr.figure(plot, dpi=100).title("Figure 14.3.1", "A title", "Safety")
    for i in range(5):
        report = report.footnote(f"Note {i}: how the numbers were made.")
    report.page(orientation="landscape", font_size=9).save(tmp_path / "one.rtf")
    assert len(seen) == len(plot.pages)
    for i, page in enumerate(plot.pages):
        zoom, size = seen[i]
        least = min(t.get_fontsize() for t in texts(page))
        assert least * zoom >= 6.49
        page.set_size_inches(size, forward=False)
    check_readable(plot)


def printed(page: Any, zoom: float) -> tuple[Any, float]:
    """Print the page so much smaller. Gives the size in which it was laid out, and
    how large its texts are on the paper."""
    seen: list[tuple[Any, float]] = []
    before = page.hooks
    page.hooks = [
        *before, lambda: seen.append((page.get_size_inches().copy(), page.dpi)),
    ]  # fmt: skip
    own = page.get_size_inches().copy()
    page.set_size_inches(own * zoom, forward=False)
    out = BytesIO()
    page.savefig(out, format="png", dpi=100)
    page.set_size_inches(own, forward=False)
    page.hooks = before
    size, dpi = seen[-1]
    least = min(t.get_fontsize() for t in texts(page))
    assert np.frombuffer(out.getvalue()[16:24], ">u4") == pytest.approx(
        own * zoom * 100, abs=1.5
    )
    return size, least * dpi / 100


@pytest.mark.parametrize("name", ["dots", "swimmer", "forest", "waterfall"])
@pytest.mark.parametrize("zoom", [0.9, 0.7])
def test_a_figure_with_rows_can_be_read_when_it_is_printed_smaller(
    name: str, zoom: float
) -> None:
    plot = figures()[name]
    page = plot.pages[0]
    own = page.get_size_inches().copy()
    size, text = printed(page, zoom)
    assert text >= 6.49
    assert list(page.get_size_inches()) == list(own)
    page.set_size_inches(size, forward=False)
    check_readable(plot)
