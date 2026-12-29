"""Read a data frame. Everything that is odd in real data is dealt with here."""

from __future__ import annotations

import datetime as dt
import decimal
import math
import re
from collections.abc import Hashable, Iterable, Mapping, Sequence
from difflib import SequenceMatcher
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np
from numpy.typing import NDArray

from ._errors import InputError, nearest, warn

Mask = NDArray[np.bool_]
Codes = NDArray[np.int64]
Floats = NDArray[np.float64]

TINY = 1e-70
"""pandas reads the zero of a SAS transport file as 5.4e-79."""

_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_RULE = re.compile(rf"\s*(>=|<=|>|<)\s*({_NUMBER})\s*")
_SIGNS = {
    ">=": np.greater_equal,
    "<=": np.less_equal,
    ">": np.greater,
    "<": np.less,
}


def is_frame(value: Any) -> bool:
    """Is this a table, and not a list of column names?"""
    if isinstance(value, Data):
        return True
    if value is None or isinstance(value, str | Mapping | Sequence):
        return False
    try:
        nw.from_native(value, eager_only=True)
    except TypeError:
        return False
    return True


def plain(value: Any) -> Any:
    """A plain Python value. Everything that means "no value" is ``None``."""
    if value is None:
        return None
    if hasattr(value, "item"):
        value = value.item()
    if isinstance(value, decimal.Decimal):
        value = float(value)
    if isinstance(value, float):
        if math.isnan(value):
            return None
        return 0.0 if abs(value) < TINY else value
    if isinstance(value, str):
        return value if value.strip() else None
    return None if type(value).__name__ in ("NAType", "NaTType") else value


def text_of(value: Any) -> str:
    """How a value of the data prints as the name of a row or column."""
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, dt.datetime) and value.time() == dt.time():
        return value.date().isoformat()
    return str(value).strip()


class Data:
    """A data frame of any kind, read once."""

    def __init__(self, native: Any, labels: Mapping[str, str] | None = None) -> None:
        if isinstance(native, Data):
            labels = labels or native.labels
            native = native.native
        native = _with_names(native)
        try:
            self.frame = nw.from_native(native, eager_only=True)
        except TypeError:
            kind = type(native).__name__
            hint = " Write .collect() behind it." if kind == "LazyFrame" else ""
            raise InputError(
                f"This needs a data frame of pandas or Polars, not {kind!r}.{hint}"
            ) from None
        self.native: Any = native
        self.names: list[str] = [str(c) for c in self.frame.columns]
        self.count = len(self.frame)
        found = getattr(native, "attrs", {}).get("labels") or {}
        self.labels: dict[str, str] = {
            str(k): str(v).strip()
            for k, v in {**found, **(labels or {})}.items()
            if v is not None and str(v).strip()
        }
        self._lists: dict[str, list[Any]] = {}
        self._codes: dict[str, tuple[Codes, list[Any]]] = {}

    # ---- columns

    def need(self, name: Any, word: str) -> str:
        """The column, or an error that helps. ``word`` is what the user wrote."""
        if str(name) in self.names:
            return str(name)
        raise InputError(
            f"{word}: there is no column {name!r}. "
            + nearest(name, self.names, "The columns are")
        )

    def values(self, name: str, word: str = "columns") -> list[Any]:
        """The values, with ``None`` where there is none."""
        if name not in self._lists:
            self.need(name, word)
            values = [plain(v) for v in self.frame[name].to_list()]
            if self.frame[name].dtype == nw.Float32():  # 5.1 comes as 5.0999999
                values = [None if v is None else float(f"{v:.7g}") for v in values]
            self._lists[name] = values
        return self._lists[name]

    def codes(self, name: str, word: str = "columns") -> tuple[Codes, list[Any]]:
        """A number for each different value, -1 for none, and the values."""
        if name not in self._codes:
            seen: dict[Hashable, int] = {}
            try:
                codes = np.fromiter(
                    (
                        -1 if v is None else seen.setdefault(v, len(seen))
                        for v in self.values(name, word)
                    ),
                    np.int64,
                    self.count,
                )
            except TypeError:
                raise InputError(
                    f"{word}: {name} holds lists. It needs one value in each row."
                ) from None
            self._codes[name] = codes, list(seen)
        return self._codes[name]

    def floats(self, name: str, word: str = "columns") -> Floats:
        """The numbers, ``nan`` where there is none."""
        out = []
        for value in self.values(name, word):
            try:
                out.append(math.nan if value is None else float(value))
            except (TypeError, ValueError):
                raise InputError(
                    f"{word}: {name} must hold numbers, but it holds {value!r}."
                ) from None
        return np.asarray(out, np.float64)

    def times(self, name: str) -> Floats:
        """The numbers of ``time=``. None of them is below 0."""
        out = self.floats(name, "time=")
        below = int((out < 0).sum())
        if below:
            raise InputError(
                f"time=: {name} is negative in {below} row{'' if below == 1 else 's'} "
                f"({np.nanmin(out):g}). Times start at 0."
            )
        return out

    def may_hold(self, name: str, text: str) -> bool:
        """Is this one of the values?"""
        return any(same_value(v, text) for v in self.codes(name)[1])

    def is_number(self, name: str) -> bool:
        if self.frame[name].dtype.is_numeric():
            return True
        values = self.codes(name)[1]
        return bool(values) and all(
            isinstance(v, int | float) and not isinstance(v, bool) for v in values
        )

    def is_yes_no(self, name: str) -> bool:
        """True and False only."""
        values = self.codes(name)[1]
        return bool(values) and all(isinstance(v, bool) for v in values)

    def is_date(self, name: str) -> bool:
        values = self.codes(name)[1]
        return bool(values) and all(isinstance(v, dt.date) for v in values)

    def declared(self, name: str) -> Sequence[Any] | None:
        """The order that the column itself brings.

        ``.astype("category")`` sorts from A to Z, and that is an order only if the
        column says so.
        """
        found = self.categories(name)
        if found is None or isinstance(self.frame[name].dtype, nw.Enum):
            return found
        try:
            by_itself = [*found] == sorted(found)
        except TypeError:
            by_itself = False
        return None if by_itself and not self.native[name].cat.ordered else found

    def categories(self, name: str) -> Sequence[Any] | None:
        """All values that the column could have, if it says so."""
        kind = self.frame[name].dtype
        if isinstance(kind, nw.Enum):
            return [*kind.categories]
        if hasattr(self.native, "attrs"):
            own = getattr(self.native[name], "cat", None)
            if own is not None:
                return [plain(v) for v in own.categories]
        return None

    def partner(self, name: str) -> dict[Any, Any] | None:
        """The numbers of ``AVISITN`` for the texts of ``AVISIT``.

        Only if each text has exactly one number.
        """
        other = f"{name}N"
        if other not in self.names or not self.is_number(other):
            return None
        out: dict[Any, Any] = {}
        for text, number in zip(self.values(name), self.values(other), strict=True):
            if text is None:
                continue
            if number is None or out.setdefault(text, number) != number:
                return None
        return out

    def label(self, name: str) -> str:
        return self.labels.get(name) or name

    # ---- rows

    def keep(self, mask: Mask) -> Data:
        if mask.all():
            return self
        kept = self.frame.filter(mask.tolist()).to_native()
        return Data(kept, self.labels)

    def where(self, rows: Any, word: str = "where=") -> Mask:
        """Which rows fulfil ``{"SEX": "F", "AGE": ">=65"}``: all must be true."""
        out = np.ones(self.count, bool)
        if rows is None:
            return out
        if not isinstance(rows, Mapping):
            raise InputError(
                f'{word} is a dictionary, for example {{"sex": "female"}}, '
                f"not {rows!r}."
            )
        for name, want in rows.items():
            out &= self._matches(self.need(name, word), want, word)
        return out

    def _matches(self, name: str, want: Any, word: str) -> Mask:
        if isinstance(want, Mapping):
            raise InputError(
                f"{word}: write a value or a list for {name}, not a dictionary."
            )
        wants = (
            list(want) if isinstance(want, list | tuple | set | frozenset) else [want]
        )
        codes, values = self.codes(name, word)
        hit = np.zeros(len(values) + 1, bool)  # the last one is for "no value"
        for one in wants:
            hit |= self._hits(name, plain(one), values, word)
        return hit[codes]

    def _hits(
        self, name: str, want: Any, values: list[Any], word: str, quiet: bool = False
    ) -> Mask:
        """For each different value, and last for "no value": is it meant?"""
        out = np.zeros(len(values) + 1, bool)
        if want is None:
            out[-1] = True
            return out
        same = [same_value(v, want) for v in values]
        rules = _rules(want) if isinstance(want, str) and not any(same) else None
        numbers = _as_numbers(values) if rules else None
        if rules and (numbers is not None or not quiet):
            if numbers is None:
                raise InputError(
                    f"{word}: {want!r} needs a column of numbers, "
                    f"but {name} holds {values[0]!r}."
                )
            ok = np.ones(len(values), bool)
            for sign, limit in rules:
                ok &= _SIGNS[sign](numbers, limit)
            out[:-1] = ok
            return out
        if not any(same) and isinstance(want, str) and want.lstrip()[:1] in _FIRST:
            if self.is_number(name) or self.is_date(name):
                if found := re.fullmatch(r"\s*(?:!=|<>)\s*(.*)", want):
                    raise InputError(
                        f"{word}: there is no rule for 'not equal'. Take the rows out "
                        f'before: data[data["{name}"] != {found[1]}].'
                    )
                raise InputError(
                    f"{word}: {want!r} is no rule for {name}. Write for example "
                    "'>=65', or '>=18, <65'. A rule needs a number."
                )
        out[:-1] = same
        if not any(same):
            self._never(name, want, values, word, quiet)
        return out

    def _never(
        self, name: str, want: Any, values: list[Any], word: str, quiet: bool
    ) -> None:
        """A value that is not in the data: a typing mistake, or nobody yet?"""
        if _other_kind(values, want):
            some = " and ".join(
                str(v) if isinstance(v, bool) else text_of(v)
                for v in sorted(values, reverse=True)
            )
            raise InputError(f"{word}: {name} holds {some}, not {want!r}.")
        texts = [text_of(v) for v in values]
        close = next((t for t in texts if _typing_mistake(t, text_of(want))), None)
        known = {text_of(v) for v in self.categories(name) or ()}
        if close is not None and text_of(want) not in known:
            raise InputError(
                f"{word}: {name} never holds {want!r}. Did you mean {close!r}?"
            )
        if not quiet:
            more = ", ..." if len(texts) > 12 else ""
            warn(
                f"{word}: {name} never holds {want!r}, so the count is 0. "
                f"It holds {', '.join(map(repr, texts[:12])) or 'nothing'}{more}."
            )


_FIRST = ("<", ">", "=", "!", "≤", "≥")
"""How a text begins that is meant as a rule."""


def _with_names(native: Any) -> Any:
    """Every column needs its own name, and it must be text."""
    if not hasattr(native, "loc") or not hasattr(native, "columns"):
        return native  # only pandas allows anything else
    names = [*native.columns]
    texts = [str(n) for n in names]
    if len(set(texts)) < len(texts):
        twice = next(t for t in texts if texts.count(t) > 1)
        raise InputError(
            f"The data have two columns {twice!r}. Give every column its own name."
        )
    return native if texts == names else native.set_axis(texts, axis=1)


def _other_kind(values: Sequence[Any], want: Any) -> bool:
    """Are the data True and False and ``want`` a number or a text, or the reverse?

    Nobody who writes this means "count nobody".
    """
    if values and all(isinstance(v, bool) for v in values):
        words = {"yes", "no", "true", "false", "y", "n", "1", "0"}
        return not isinstance(want, bool) and text_of(want).lower() in words
    return isinstance(want, bool) and {*values} == {0, 1}


def _typing_mistake(have: str, want: str) -> bool:
    a, b = (re.sub(r"\s+", " ", t).strip().casefold() for t in (have, want))
    if a == b:
        return True
    if re.findall(r"\d+", a) != re.findall(r"\d+", b):
        return False  # Week 2 and Week 4 are both right
    return min(len(a), len(b)) > 4 and SequenceMatcher(None, a, b).ratio() >= 0.85


def same_value(value: Any, want: Any) -> bool:
    """1, 1.0 and "1" are the same; "Y" and "y" are not."""
    if value == want and isinstance(value, bool) == isinstance(want, bool):
        return True
    if isinstance(value, bool) or isinstance(want, bool):
        return False
    if isinstance(value, str) != isinstance(want, str):
        return text_of(value) == text_of(want)
    return isinstance(value, str) and value.strip() == want.strip()


def _rules(text: str) -> list[tuple[str, float]] | None:
    out = []
    for part in text.split(","):
        found = _RULE.fullmatch(part)
        if found is None:
            return None
        out.append((found[1], float(found[2])))
    return out


def _as_numbers(values: Iterable[Any]) -> Floats | None:
    try:
        return np.asarray([float(v) for v in values], np.float64)
    except (TypeError, ValueError):
        return None
