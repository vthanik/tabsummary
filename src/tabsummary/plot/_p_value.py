"""How the p-values of a figure are printed: ``.precision(p=".4f")``."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

from .._errors import InputError
from .._groups import many
from .._precision import DEFAULTS, check_fits
from .._print import is_precision, p_value

_FORMAT = ContextVar("format of p-values", default=DEFAULTS["p"])


def p_printed(value: float) -> str:
    """A p-value as it stands in the figure that is being made."""
    return p_value(value, _FORMAT.get())


@contextmanager
def p_format(text: str | None) -> Iterator[None]:
    """All figures made inside print their p-values like this."""
    token = _FORMAT.set(text or DEFAULTS["p"])
    try:
        yield
    finally:
        _FORMAT.reset(token)


def checked_p_format(text: object) -> str:
    """``p=`` of ``.precision()``."""
    if is_precision(text):
        check_fits("p", str(text))
        return str(text)
    if isinstance(text, int) and not isinstance(text, bool) and text > 0:
        raise InputError(
            f"precision(): p={text} is no format. For {many(text, 'decimal')} write "
            f'.precision(p=".{text}f").'
        )
    raise InputError(
        f'precision(): p={text!r} is no format. Write for example .precision(p=".4f") '
        "for four decimals."
    )
