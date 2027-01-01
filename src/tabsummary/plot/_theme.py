"""The look of a whole figure: ``"clinical"``, ``"journal"``, or one of your own."""

from __future__ import annotations

from typing import Any

from .._errors import InputError, nearest
from ._parts import EACH, PARTS, Say, checked, checked_list

SERIF = ("Times New Roman", "Liberation Serif", "Tinos", "DejaVu Serif")
"""Times, and fonts with the same letters for computers without it."""
NAMED: dict[str, tuple[Say, ...]] = {
    "clinical": (),
    "journal": (Say("font", {"names": SERIF}),),
}
LETTERS = ("fontsize", "color")


def says_of(theme: Any, where: str = "theme()") -> tuple[Say, ...]:
    """What a theme says, by its name or by the attributes of an object.

    An object can come from another package, so only its attributes are read. A
    ``tabreport.Theme`` has its ``base`` and its ``steps``. Others have ``font``,
    ``fontsize``, ``color`` and the lists of ``.groups()``.
    """
    if isinstance(theme, str):
        if theme.casefold() in NAMED:
            theme = theme.casefold()
        if theme not in NAMED:
            raise InputError(
                f"{where}: {theme!r} is no theme. {nearest(theme, NAMED, 'Themes are')}"
            )
        return NAMED[theme]
    base, steps = getattr(theme, "base", None), getattr(theme, "steps", None)
    if isinstance(base, str) and isinstance(steps, tuple):
        return (*says_of(base), *_of_steps(steps))
    said = {
        word: value for word in ("font", *LETTERS, *EACH)
        if (value := getattr(theme, word, None)) is not None and not callable(value)
    }  # fmt: skip
    if not said:
        raise InputError(
            f'{where}: write "clinical" or "journal", or give a theme of your own, '
            f"not {theme!r}. The same look for several figures is also a function of "
            "yours: .pipe(my_look)."
        )
    font = {w: checked(where, w, said[w]) for w in LETTERS if w in said}
    if names := said.get("font"):
        font["names"] = (names,) if isinstance(names, str) else tuple(names)
    lists = {w: checked_list(w, said[w]) for w in EACH if w in said}
    says = Say("font", font), Say("groups", lists)
    return tuple(s for s in says if s.words)


def _of_steps(steps: tuple[Any, ...]) -> list[Say]:
    """The steps of a report that a figure has too: the font, the title, the notes."""
    out = []
    for name, _, words in steps:
        if name == "font":
            names = {"names": (words["name"],)} if "name" in words else {}
            size = {w: words[w] for w in LETTERS if w in words}
            out.append(Say("font", names | size))
        elif name in ("title", "add_footnote"):
            look = {w: words[w] for w in PARTS[name].words if w in words}
            out.append(Say(name, look))
    return [one for one in out if one.words]
