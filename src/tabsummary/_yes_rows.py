"""``rows=["diabetes", "asthma"]``: one row for each yes/no variable.

What counts as yes is never a guess: Y beside N, 1 beside 0, True beside False. Any
other value stops, or the row would print a wrong 0.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from typing import Any

import numpy as np

from ._cells import Records
from ._data import Mask, as_code, as_list, same_value, text_of
from ._errors import InputError
from ._groups import many, natural
from ._missing import first_ten
from ._patterns import each_name
from ._rows_words import written

PAIRS: tuple[tuple[Any, Any], ...] = (("Y", "N"), (1, 0), (True, False))
OPPOSITE = {"yes": "no", "y": "n", "true": "false", "1": "0"}
KEY = "missing beside yes"


def is_list(rows: Any) -> bool:
    return isinstance(rows, list | tuple) and bool(rows)


def rows_of_list(records: Records, names: Any, yes: Any) -> dict[str, Any]:
    """The text of each row and its condition: ``{"Diabetes": {"DIABFL": "Y"}}``."""
    if yes is not None and (isinstance(yes, Mapping) or len(as_list(yes)) != 1):
        raise InputError(
            'add_count(): yes= is one value, yes="Yes", and the same for all variables '
            f"in rows=, not {yes!r}."
        )
    out: dict[str, Any] = {}
    of: dict[str, str] = {}
    for name in each_name(names, records.names, "add_count(): rows="):
        name = _need(records, name)
        if name in of.values():
            raise InputError(f"add_count(): {name} is listed twice in rows=.")
        text = records.label(name).strip() or name
        if text in out:
            raise InputError(
                f"add_count(): {of[text]} and {name} both have the label {text!r}, so "
                "nobody could tell their rows apart. Give them two texts with "
                f"labels={{{written(of[text])}: ..., {written(name)}: ...}}."
            )
        out[text], of[text] = {name: _yes_of(records, name, yes)}, name
    return out


def check_yes(rows: Any, yes: Any) -> None:
    if yes is not None and not is_list(rows):
        raise InputError(
            "add_count(): yes= belongs to a list of yes/no variables, "
            f'rows=["diabetes", "asthma"], yes={yes!r}. In a dictionary each row has '
            'its value: rows={"Diabetes": {"diabetes": "Yes"}}.'
        )


def _need(records: Records, name: Any) -> str:
    try:
        return records.need(name, "add_count(): rows=")
    except InputError as error:
        if not isinstance(name, str) or records.has(name):
            raise
        raise InputError(
            f"{error} A list holds the names of yes/no variables. For texts of your "
            f"own write a dictionary: rows={{{written(name)}: {{}}, ...}}."
        ) from None


def _yes_of(records: Records, name: str, yes: Any) -> Any:
    """The condition for this variable."""
    values = records.codes(name)[1]
    shown = sorted(values, key=lambda v: natural(text_of(v)))
    held = ", ".join(map(as_code, shown[:8])) + ", ..." * (len(shown) > 8)
    if yes is None:
        for own, no in PAIRS:
            if all(same_value(v, own) or same_value(v, no) for v in values):
                records.expect(name, own)  # perhaps nobody has it
                return own
        also = [v for v in shown if str(v).lower() in OPPOSITE]
        what = (
            f"To count all words for yes write rows={written({name: {name: also}})}."
            if len(also) > 1 else "Name the value that you count: "
            f"add_count(rows={written([name])}, yes={written([*also, values[0]][0])})."
        )  # fmt: skip
        raise InputError(
            f"add_count(): {name} holds {held}. In rows= only Y, 1 and True are yes, "
            f"and N, 0 and False are no. {what}"
        )
    if any(same_value(v, yes) for v in values):
        return _as_held(name, values, yes)
    no = OPPOSITE.get(text_of(yes).casefold())
    if all(text_of(v).casefold() == no for v in values):
        records.expect(name, yes)
        return yes
    raise InputError(
        f"add_count(): {name} never holds {yes!r}, the value of yes=. It holds {held}. "
        "Variables with another word for yes belong in a step of its own: "
        f"add_count(rows={written([name])}, yes=...)."
    )


def _as_held(name: str, values: Sequence[Any], yes: Any) -> Any:
    """``yes=``, which somebody has. Another word for yes beside it is a trap."""
    also = [
        v for v in values
        if text_of(v).casefold() in OPPOSITE and not same_value(v, yes)
    ]  # fmt: skip
    if also and text_of(yes).casefold() in OPPOSITE:
        both = written({name: {name: [yes, *also]}})
        raise InputError(
            f"add_count(): {name} also holds {', '.join(map(as_code, also))}, and only "
            f"yes={yes!r} would count. To count both write rows={both}."
        )
    return [yes] if str(yes)[:1] in "<>=!" else yes  # a list means exactly this text


# ---- the note


def missing_beside_yes(
    records: Records, where: Mapping[str, Any], name: str, at: Any, risk: Mask | None
) -> int:
    """Subjects who are not counted, and perhaps only because ``name`` is missing.

    ``at``: the records of the page. ``risk``: who can have it at all.
    """
    others = {k: v for k, v in where.items() if k != name}
    chosen = np.zeros(len(records.kept), bool)
    chosen[at] = True
    chosen &= records.kept & records.meets(others, "where=")
    yes = chosen & records.meets({name: where[name]}, "where=")
    empty = chosen & (records.codes(name)[0] < 0)
    lost = np.setdiff1d(records.subject[empty], records.subject[yes])
    return len(lost if risk is None else lost[risk[lost]])


def notes_of_missing(kept: dict[Any, Any]) -> Iterator[tuple[Any, str]]:
    """Each page and its note: ``Diabetes (1 subject), Hypertension (2 subjects)``."""
    for page, found in kept.pop(KEY, {}).items():
        each = [f"{text} ({many(n, 'subject')})" for text, n in found.items() if n]
        if each:
            yield page, f"A missing value is not counted as yes: {first_ten(each)}."
