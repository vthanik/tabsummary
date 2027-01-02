"""How the numbers of a figure are printed: ``.precision(p=".4f", estimate=".1f")``."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from .._errors import InputError
from .._groups import many
from .._precision import DEFAULTS, check_fits, check_percent
from .._print import Places, is_precision, number, p_value

USUAL = {"p": DEFAULTS["p"], "estimate": ".2f"}
"""The statistics that a figure can print with other decimals."""
EXAMPLES = {"p": ".4f", "estimate": ".1f"}
_FORMATS = ContextVar[Mapping[str, str]]("formats of the numbers", default=USUAL)
_NO_DATA = Places(0, 0, 0)
"""The decimals of the data say nothing here: a format such as ``"data+1"`` stops."""


def p_printed(value: float) -> str:
    """A p-value as it stands in the figure that is being made."""
    return p_value(value, _FORMATS.get()["p"])


def estimate_printed(value: float) -> str:
    """An estimate or one of its limits, in a forest plot of a data frame."""
    return number(value, _FORMATS.get()["estimate"], _NO_DATA)


@contextmanager
def formats(said: Mapping[str, str]) -> Iterator[None]:
    """All figures made inside print their numbers like this."""
    token = _FORMATS.set({**USUAL, **said})
    try:
        yield
    finally:
        _FORMATS.reset(token)


def of_theme(theme: Any) -> dict[str, str]:
    """What the theme of the study says with ``.precision(p=".4f")``.

    Estimates print with another format only in a forest plot of a data frame, which
    belongs to no study.
    """
    steps = [one for one in getattr(theme, "steps", ()) if one.name == "precision"]
    said = [one.words["p"] for one in steps if "p" in one.words]
    return {"p": str(said[-1])} if said and is_precision(said[-1]) else {}


def checked_format(word: str, text: object) -> str:
    """``p=`` or ``estimate=`` of ``.precision()``."""
    if is_precision(text):
        check_fits(word, str(text))
        check_percent(word, str(text))
        if str(text).startswith("data"):
            raise InputError(
                f"precision(): {word}={text!r} looks at the decimals of your data, and "
                "a figure does not. Write for example "
                f'.precision({word}="{EXAMPLES[word]}").'
            )
        return str(text)
    if isinstance(text, int) and not isinstance(text, bool) and text >= 0:
        raise InputError(
            f"precision(): {word}={text} is no format. For {many(text, 'decimal')} "
            f'write .precision({word}=".{text}f").'
        )
    raise InputError(
        f"precision(): {word}={text!r} is no format. Write for example "
        f'.precision({word}="{EXAMPLES[word]}").'
    )
