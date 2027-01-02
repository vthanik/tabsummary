"""The page with the names of all parts says what the package can do.

What no test here sees, because the tests of this package have no browser: if a line of
code really stays on one line, if the bar stays in view while the page scrolls, if the
drawing keeps its place when another part is chosen, and where the Tab key goes. The
tests read the rules in the CSS and the script that are there for it: the Enter and the
Space key on a part, Tab after Copy, the scroll to a part that the bar hides, and the
bar at the bottom on a phone. They go red if a rule is removed, and not if another rule
works against it. So look at the page in a browser at 1400, 1000, 700 by 390 and 390
pixels after a change of these files.
"""

from __future__ import annotations

import ast
import inspect
import json
import re
import sys
from pathlib import Path

import pytest

import tabsummary as ts
from tabsummary.plot._nouns import NOUNS

sys.path.append(str(Path(__file__).parents[2] / "tools"))
import graph_layout


def test_every_noun_is_in_the_drawing_but_the_rare_ones():
    _, used = graph_layout.drawings()
    assert {*NOUNS} - {*used} == {"x2_axis", "y2_axis"}


@pytest.mark.parametrize("code", graph_layout.CODE.values())
def test_every_program_is_a_real_call(code):
    call = ast.parse(code, mode="eval").body
    method = inspect.signature(getattr(ts.plot.Figure, call.func.id))
    method.bind(None, *call.args, **{k.arg: k.value for k in call.keywords})


def test_every_part_that_has_a_method_names_it():
    shown = graph_layout.graph_names(lambda name: f"#{name}")
    for key in NOUNS:
        if hasattr(ts.plot.Figure, key):
            assert key in graph_layout.CODE or key.endswith("_axis"), key
    assert shown.count("\n") == len(NOUNS) + 1


def test_the_explanation_stands_above_the_picture_with_a_line_to_copy():
    page = graph_layout.graph_layout(lambda name: f"#{name}")
    assert page.index("<aside") < page.index('class="draw"')
    bar = page[page.index("<aside") : page.index("</aside>")]
    assert 'aria-live="polite"' in bar and "<button" in bar
    (info,) = re.findall(r"const INFO=(\{.*?\});", page)
    lines = {key: one["line"] for key, one in json.loads(info).items()}
    assert lines["grid"] == 'plot = plot.grid(color="lightgray")'
    assert lines["gutter"] == ""  # No method changes it.


HERE = Path(graph_layout.__file__).parent
CSS = (HERE / "graph_layout.css").read_text("utf-8")
SCRIPT = (HERE / "graph_layout.js").read_text("utf-8")


def rule(selector: str) -> str:
    """What the first rule for exactly this selector says."""
    found = re.search(rf"^{re.escape(selector)}\{{([^}}]*)\}}", CSS, re.M)
    assert found, selector
    return found[1]


def test_no_line_of_code_breaks():
    """88 signs are 690 pixels, and the bar has 850 in a window of 1000."""
    assert max(len(f"plot = plot.{code}") for code in graph_layout.CODE.values()) <= 88
    assert "pre-wrap" not in CSS and "anywhere" not in CSS
    assert {"white-space:pre", "overflow-x:auto"} <= {*rule("pre").split(";")}


def test_the_bar_stays_while_the_page_scrolls():
    assert {"position:sticky", "top:var(--head)"} <= {*rule("aside").split(";")}


def test_the_bar_has_room_for_the_longest_text():
    """A hidden copy for each part lies at the same place, so the highest one counts."""
    assert "for(const k in INFO){show(k);const one=now.cloneNode(true)" in SCRIPT
    assert "one.inert=true" in SCRIPT and "bar.append(one)" in SCRIPT
    assert "display:grid" in rule("aside") and "grid-area:1/1" in rule(".now")
    assert ".now[inert]{visibility:hidden}" in CSS


def test_the_keys_stop_once_at_each_part():
    """A part that only listens for the focus takes it too, without a name."""
    loop = SCRIPT[SCRIPT.index("for(const p of all){const k=p.dataset.k;") :]
    once = loop.index("if(seen.has(k))")
    for word in ('addEventListener("focus"', 'addEventListener("keydown"', "tabIndex=0",
                 'setAttribute("aria-label"'):  # fmt: skip
        assert loop.index(word) > once, word


def test_enter_and_space_go_to_the_copy_button_and_never_scroll():
    """Space scrolled the page at a part without a line of code, such as the panel."""
    keys = SCRIPT[SCRIPT.index('p.addEventListener("keydown"') :].partition("});")[0]
    then = keys.partition("{")[2]
    assert 'e.key==="Enter"' in keys and 'e.key===" "' in keys
    assert then.index("e.preventDefault()") < then.index("INFO[k].line")
    assert "from=p;copy.focus()" in then


def test_tab_after_copy_goes_on_from_the_part():
    leave = SCRIPT[SCRIPT.index('bar.addEventListener("keydown"') :].partition("});")[0]
    assert 'e.key==="Escape"' in leave and "from?.focus()" in leave
    assert 'e.key==="Tab"&&!e.shiftKey&&e.target===copy' in leave


def test_a_part_with_the_focus_is_clear_of_the_bar():
    """It has the height of the bar as its margin, at the end where the bar is."""
    focus = SCRIPT[SCRIPT.index('p.addEventListener("focus"') :].partition("});")[0]
    assert "p.style.scrollMargin=" in focus and "bar.offsetHeight" in focus
    scroll = focus.index('scrollIntoView({block:"nearest"})')
    assert focus.index("scrollMargin=") < scroll


def test_only_one_piece_of_each_part_is_read_aloud():
    """A further piece of the same part had a role, and no name."""
    assert 'if(seen.has(k)){p.setAttribute("aria-hidden","true");continue}' in SCRIPT


def test_on_a_phone_the_bar_is_at_the_bottom():
    (narrow,) = re.findall(r"@container\(max-width:560px\)\{aside\{([^}]*)\}", CSS)
    assert {"top:auto", "bottom:0", "order:1"} <= {*narrow.split(";")}


def _light(color: str) -> float:
    each = [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (
        c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in each
    )
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def test_each_part_of_a_drawing_has_its_own_color():
    """In "Axes" the border, the grid lines and the axis had one color."""
    drawn, used = graph_layout.drawings()
    for drawing in drawn:
        parts = dict(
            re.findall(r'class="p [a-z]+" data-k="(\w+)" style="--own:(#\w+)', drawing)
        )
        keys = {*re.findall(r'data-k="(\w+)"', drawing)}
        assert keys == {*parts}, "a part without a color"
        one = {k: v for k, v in parts.items() if k not in ("x_axis", "y_axis")}
        assert len({*one.values()}) == len(one), one
    for key in used:  # text in this color on the light card, and white text on it
        assert 1.05 / (_light(graph_layout.COLORS[key]) + 0.05) >= 4.5, key
