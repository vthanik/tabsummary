"""Read a data frame. Everything that is odd in real data is dealt with here."""

from __future__ import annotations

import datetime as dt
import decimal
import math
import re
from collections import Counter
from collections.abc import Collection, Hashable, Iterable, Mapping, Sequence
from difflib import SequenceMatcher
from typing import Any

import narwhals.stable.v2 as nw
import numpy as np
from numpy.typing import NDArray

from ._date_texts import WRONG, form_of
from ._errors import InputError, nearest, warn
from .stat._input import without_sas_zeros

Mask = NDArray[np.bool_]
Codes = NDArray[np.int64]
Floats = NDArray[np.float64]

_SAS_ZERO = 16.0**-65
"""pandas reads each zero of a SAS transport file as this number, 5.4e-79."""

_NUMBER = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_RULE = re.compile(rf"\s*(>=|<=|>|<)\s*({_NUMBER})\s*")
_RANGE = re.compile(
    rf"\s*({_NUMBER})\s*(?:-|\u2013|\u2014|to|through)\s*({_NUMBER})\s*"
)
_AND_MORE = re.compile(rf"\s*({_NUMBER})\s*\+\s*")
_DAY = r"\d{4}(?:-\d\d(?:-\d\d(?:[T ]\d\d(?::\d\d(?::\d\d)?)?)?)?)?"
_CLOCK = r"(?:(?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d)?|24:00(?::00)?)"
_DATE_RULE = re.compile(rf"\s*(>=|<=|>|<)\s*({_DAY}|{_CLOCK})\s*")
_TIME = re.compile(rf"{_CLOCK}(?:[.,]\d+)?")
_ISO = re.compile(rf"{_DAY}(?:[.,]\d+)?(?:Z|[-+]\d\d:?\d\d)?")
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


def plain(value: Any, finished: bool = False) -> Any:
    """A plain Python value. Everything that means "no value" is ``None``.

    ``finished``: a number that somebody calculated, such as a p-value of 1e-75. There
    only the exact zero of a SAS transport file is 0.
    """
    if value is None:
        return None
    if isinstance(value, range):  # 65 to 74 also holds 74.5
        if value.step != 1 or not value:
            raise InputError(
                f"{value!r} is not clear here. Write the numbers as a list, or a rule "
                'such as ">=65, <75".'
            )
        return f">={value.start}, <{value.stop}"
    if hasattr(value, "item") and not getattr(value, "ndim", 0):
        value = value.item()
    if isinstance(value, decimal.Decimal):
        value = float(value)
    if isinstance(value, dt.timedelta) and type(value).__name__ != "NaTType":
        value = value / dt.timedelta(days=1)  # the time between two dates, in days
        value = int(value) if value.is_integer() else value
    if isinstance(value, float):
        if math.isnan(value):
            return None
        if finished:
            return 0.0 if abs(value) == _SAS_ZERO else value
        return 0.0 if 1e-82 < abs(value) < 1e-70 else value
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


def _number(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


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
                "This needs a data frame of pandas, Polars or PyArrow, not "
                f"{kind!r}.{hint}"
            ) from None
        self.native: Any = native
        self.names: list[str] = [str(c) for c in self.frame.columns]
        self.count = len(self.frame)
        found = getattr(native, "attrs", {}).get("labels") or {}
        self.labels: dict[str, str] = {
            str(k): str(v).strip()
            for k, v in {**found, **(labels or {})}.items()
            if v is not None and (str(v).strip() or k in (labels or {}))
        }
        """An empty one is from the user: a figure leaves out this name."""
        self.before: tuple[Data, Mapping[str, Any]] | None = None
        """The data before ``where=``, and what it said."""
        self.other: Data | None = None
        """The table of the subjects. A value that stands there is no typing mistake."""
        self.strict: Mapping[str, Collection[str]] | None = None
        """In a table, a value that nobody has stops, and does not only warn. These are
        the values that ``levels=`` names: they may be missing."""
        self.finished = False
        """Are these calculated numbers, and no measured values? See ``plain``."""
        self._lists: dict[str, list[Any]] = {}
        self._endless: set[str] = set()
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

    @property
    def is_pandas(self) -> bool:
        return nw.dependencies.is_pandas_dataframe(self.native)

    def values(self, name: str, word: str = "columns") -> list[Any]:
        """The values, with ``None`` where there is none."""
        if name not in self._lists:
            self.need(name, word)
            values = [plain(v, self.finished) for v in self.frame[name].to_list()]
            if self.frame[name].dtype == nw.Float32():  # 5.1 comes as 5.0999999
                values = [None if v is None else float(f"{v:.7g}") for v in values]
            self._lists[name] = values
        return self._lists[name]

    def codes(self, name: str, word: str = "columns") -> tuple[Codes, list[Any]]:
        """A number for each different value, -1 for none, and the values."""
        if name not in self._codes and (found := self._codes_of_numbers(name, word)):
            self._codes[name] = found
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

    def forget(self, name: str) -> None:
        """Free the memory of a column that is not needed again."""
        self._codes.pop(name, None)
        self._lists.pop(name, None)

    def _codes_of_numbers(self, name: str, word: str) -> tuple[Codes, list[Any]] | None:
        """The same without a step for each value, or ``None`` if that is not exact."""
        held = self.frame[self.need(name, word)]
        whole = held.dtype.is_integer()
        if held.dtype != nw.Float64 and not (whole and not held.null_count()):
            return None
        x = np.asarray(held.to_numpy())
        if x.dtype.kind not in "iuf":
            return None
        if not whole:
            x = without_sas_zeros(x)
        known = np.flatnonzero(x == x)
        found, first, codes = np.unique(
            x[known], return_index=True, return_inverse=True
        )
        order = np.argsort(first)
        place = np.empty(len(order), np.int64)
        place[order] = np.arange(len(order))
        out = np.full(self.count, -1, np.int64)
        out[known] = place[codes]
        return out, found[order].tolist()

    def floats(self, name: str, word: str = "columns") -> Floats:
        """The numbers, ``nan`` where there is none."""
        if self.is_date(name):
            raise InputError(
                f"{word}: {name} must be numeric, but it holds dates. Calculate the "
                'days first: df["days"] = df["end"] - df["start"].'
            )
        out = []
        for value in self.values(name, word):
            try:
                out.append(math.nan if value is None else float(value))
            except (TypeError, ValueError):
                raise InputError(
                    f"{word}: {name} must be numeric, but it holds {value!r}."
                ) from None
        return np.asarray(out, np.float64)

    def no_text(self, name: str, word: str, hint: str = "") -> None:
        """Stop at a column of text: "0.125" gets no decimals, and "12" no mean."""
        if self.is_number(name) or not (found := self.codes(name)[1]):
            return
        for value in found:
            if isinstance(value, bool) or _number(value) is None:
                raise InputError(
                    f"{word}: {name} must be numeric, but it holds {value!r}.{hint}"
                )
        raise InputError(
            f"{word}: {name} holds numbers as text. Convert the column first."
        )

    def finite(self, name: str, word: str = "columns") -> Floats:
        """The numbers for a figure. An infinite one has no place on an axis."""
        out = self.floats(name, word)
        many = int(np.isinf(out).sum())
        if many and name not in self._endless:
            self._endless.add(name)
            is_, count_ = ("is", "counts") if many == 1 else ("are", "count")
            warn(
                f"{name}: {many} value{'s' * (many > 1)} {is_} infinite and {count_} "
                "as missing."
            )
        return np.where(np.isinf(out), np.nan, out)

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

    def number_column(self, name: str) -> str | None:
        """``AVISITN`` for ``AVISIT`` (ADaM), or ``VISITNUM`` for ``VISIT`` (SDTM).

        A name in ADaM has at most 8 characters, so ``AVALCAT1`` goes with ``AVALCA1N``.
        ``AVAL`` goes with ``AVALC``.
        """
        others = [f"{name}N", f"{name}NUM"]
        if re.fullmatch(r"\w{6}[A-Z]\d", name):
            others.append(f"{name[:-2]}{name[-1]}N")
        if name.endswith("CD"):
            others.append(f"{name[:-2]}N")
        if len(name) == 8 and name[-1].isupper():
            others.append(f"{name[:-1]}N")
        if name.endswith("C"):
            others.append(name[:-1])
        for other in others:
            if other in self.names and self.is_number(other):
                return other
        return None

    def partner(self, name: str, strict: bool = False) -> dict[Any, Any] | None:
        """The numbers of ``AVISITN`` for the texts of ``AVISIT``.

        A text with several numbers, such as an unscheduled visit, takes the one that
        most rows have, then the smallest. If only few texts have exactly one number,
        the numbers say something else. ``strict``: each text has exactly one.
        """
        other = self.number_column(name)
        if other is None:
            return None
        found: dict[Any, Counter[Any]] = {}
        for text, number in zip(self.values(name), self.values(other), strict=True):
            if text is not None:
                found.setdefault(text, Counter())
                if number is not None:
                    found[text][number] += 1
        clear = sum(len(numbers) == 1 for numbers in found.values())
        if clear < len(found) * (1 if strict else 0.5):
            return None
        return {
            text: min(numbers, key=lambda x: (-numbers[x], x)) if numbers else math.inf
            for text, numbers in found.items()
        }

    def label(self, name: str) -> str:
        return self.labels.get(name, name)

    # ---- rows

    def keep(self, mask: Mask) -> Data:
        if mask.all():
            return self
        kept = self.frame.filter(mask.tolist()).to_native()
        return Data(kept, self.labels)

    def chosen(self, rows: Any) -> Data:
        """The rows of ``where=``."""
        out = self.keep(self.where(rows))
        if out is not self:
            out.before = (self, rows)
        return out

    def where(self, rows: Any, word: str = "where=") -> Mask:
        """Which rows fulfil ``{"SEX": "F", "AGE": ">=65"}``: all must be true."""
        out = np.ones(self.count, bool)
        if rows is None:
            return out
        if not isinstance(rows, Mapping):
            raise InputError(
                f"{word} is a dictionary: write {word}{_as_dictionary(rows)}, not "
                f"{rows!r}."
            )
        for name, want in rows.items():
            out &= self._matches(self.need(name, word), want, word)
        return out

    def _matches(self, name: str, want: Any, word: str) -> Mask:
        if isinstance(want, Mapping):
            raise InputError(
                f"{word}: write a value or a list for {name}, not a dictionary."
            )
        codes, values = self.codes(name, word)
        wants = self._wants(want, values)
        if self.strict is not None and isinstance(want, tuple) and len(want) == 2:
            if all(isinstance(one, int | float) for one in want):
                low, high = want
                raise InputError(
                    f"{word}: {want!r} for {name} can mean two values or a range. "
                    f'Write [{low}, {high}] for the two values, or ">={low}, <={high}" '
                    "for all from the first to the second."
                )
        if (keep := self.without(name, want, word)) is not None:
            return keep[codes]
        warn_every_number(name, wants, word)
        hit = np.zeros(len(values) + 1, bool)  # the last one is for "no value"
        so = "the count is 0" if len(wants) == 1 else "it adds nothing"
        exact = False
        if self.strict is not None and _as_numbers(values) is None:
            self._check_signs(name, want, values, word)
            exact = isinstance(want, list | tuple | set | frozenset)
        for one in wants:
            if exact and one is not None:  # ["<5"] is this text, and no limit
                same = [same_value(v, plain(one)) for v in values]
                if not any(same):
                    self._never(name, plain(one), values, word, False, so)
                hit[:-1] |= same
                continue
            hit |= self._hits(name, plain(one), values, word, so=so)
        return hit[codes]

    @staticmethod
    def _wants(want: Any, values: list[Any]) -> list[Any]:
        """One value, or several. ``"not missing"`` is ``"!="``, if nobody has it."""
        return [
            "!=" if one == "not missing" and one not in values else one
            for one in as_list(want)
        ]

    def without(self, name: str, want: Any, word: str) -> Mask | None:
        """The values that ``"!=N"`` or ``"not missing"`` leaves, the last one is empty.

        ``None``: the condition names the values that count.
        """
        values = self.codes(name, word)[1]
        unwanted = [_not_equal(one, values) for one in self._wants(want, values)]
        if all(one is None for one in unwanted):
            return None
        if None in unwanted:
            raise InputError(
                f"{word}: the list for {name} holds either the values that you "
                'want, or the ones that you do not want: ["!=A", "!=B"].'
            )
        keep = np.ones(len(values) + 1, bool)
        for text in unwanted:
            keep &= ~self._unwanted(name, str(text), values, word)
        return keep

    def _check_signs(
        self, name: str, want: Any, values: list[Any], word: str
    ) -> None:
        """Is ``"<5"`` in a text column a limit, or the text? The user must say it."""
        if isinstance(want, str) and _rules(want) and want in map(text_of, values):
            raise InputError(
                f"{word}: {want!r} is a rule for numbers, but {name} is text and also "
                f"holds exactly this text. For the text write [{want!r}]."
            )

    def _unwanted(self, name: str, text: str, values: list[Any], word: str) -> Mask:
        """The rows that ``"!=N"`` leaves out. ``"!="`` leaves out the empty cells."""
        out = np.zeros(len(values) + 1, bool)
        if not text:
            out[-1] = True
            return out
        out[:-1] = [same_value(v, text) for v in values]
        if not out.any():
            self._never(name, text, values, word, False, "nothing is excluded")
        return out

    def _after(
        self, name: str, rules: list[tuple[str, str]], values: list[Any], word: str
    ) -> Mask:
        """Which dates or times fulfil the rules? Text: 2024-01-31, or 08:30."""
        out = np.zeros(len(values) + 1, bool)
        clock = all(_TIME.fullmatch(limit) for _, limit in rules)
        kind, form = ("time", "08:30") if clock else ("date", "2024-01-31")
        for sign, limit in rules:
            if not clock and form_of(limit).state == WRONG:
                raise InputError(
                    f"{word}: there is no date {limit!r}. Write a real date, for "
                    f'example "{sign}{form}".'
                )
        parts: list[str] = []
        wrong: list[str] = []
        for i, value in enumerate(values):
            text = value.isoformat() if isinstance(value, dt.date | dt.time) else value
            text = text.strip().replace(" ", "T") if isinstance(text, str) else ""
            text = _two_digits(text)
            if _TIME.fullmatch(text) is None if clock else form_of(text).state == WRONG:
                wrong.append(text_of(value))
                continue
            fits = [_fits(text, sign, limit) for sign, limit in rules]
            out[i] = all(fits)
            if None in fits and False not in fits:
                parts.append(text)
        if 2 * len(wrong) > len(values):
            raise InputError(
                f"{word}: this rule needs a column of {kind}s, but {name} holds "
                f"{wrong[0]!r}. A {kind} as text has the form {form}."
            )
        if wrong:
            one = len(wrong) == 1
            more = ", ..." if len(wrong) > 3 else ""
            warn(
                f"{word}: {len(wrong)} value{'' if one else 's'} of {name} "
                f"{'is' if one else 'are'} no valid {kind} "
                f"({', '.join(map(repr, wrong[:3]))}{more}) and "
                f"{'is' if one else 'are'} excluded."
            )
        if parts:
            one = len(parts) == 1
            more = ", ..." if len(parts) > 3 else ""
            warn(
                f"{word}: {len(parts)} value{'' if one else 's'} of {name} "
                f"{'is' if one else 'are'} only a part of a {kind} "
                f"({', '.join(map(repr, parts[:3]))}{more}) and cannot be compared "
                f"with the limit. {'It is' if one else 'They are'} left out."
            )
        return out

    def _hits(
        self, name: str, want: Any, values: list[Any], word: str, quiet: bool = False,
        so: str = "the count is 0", listed: Collection[str] = (),
    ) -> Mask:  # fmt: skip
        """For each different value, and last for "no value": is it meant?

        ``listed``: the other levels, if this is one of several.
        """
        out = np.zeros(len(values) + 1, bool)
        if want is None:
            out[-1] = True
            return out
        same = [same_value(v, want) for v in values]
        rules = _rules(want) if isinstance(want, str) and not any(same) else None
        if rules and self.is_date(name):
            rules = None  # 2024 is a year here
        numbers = _as_numbers(values) if rules else None
        if rules and numbers is None and _date_rules(str(want)):
            if values and all(_ISO.fullmatch(str(v).strip()) for v in values):
                rules = None
        # "<65" beside "65-80" is a class that nobody has yet, beside "Y" a mistake.
        planned = quiet and any(text_of(v)[:1] in _FIRST for v in values)
        if rules and (numbers is not None or not planned):
            if numbers is None:
                raise InputError(
                    f"{word}: {want!r} needs a numeric column, "
                    f"but {name} is text and holds {values[0]!r}. For exactly this "
                    f"text write [{want!r}]."
                )
            ok = np.ones(len(values), bool)
            for sign, limit in rules:
                ok &= _SIGNS[sign](numbers, limit)
            out[:-1] = ok
            return out
        if isinstance(want, str) and not any(same) and not quiet:
            if days := _date_rules(want):
                return self._after(name, days, values, word)
        if not any(same) and isinstance(want, str) and want.lstrip()[:1] in _FIRST:
            if self.is_date(name):
                raise InputError(
                    f"{word}: {want!r} is no rule for {name}. Write for example "
                    "'>=2024-01-31', or '>=2024-01-01, <2024-07-01'."
                )
            if self.is_number(name):
                raise InputError(
                    f"{word}: {want!r} is no rule for {name}. Write for example "
                    "'>=65', or '>=18, <65'. A rule needs a number."
                )
        if not any(same) and isinstance(want, str) and self.is_number(name):
            if rule := _as_rule(want):
                raise InputError(
                    f"{word}: {name} holds numbers, and {want!r} is a text. Write "
                    f"{rule!r}."
                )
        out[:-1] = same
        if not any(same):
            self._never(name, want, values, word, quiet, so, listed)
        return out

    def _never(
        self, name: str, want: Any, values: list[Any], word: str, quiet: bool,
        so: str = "the count is 0", listed: Collection[str] = (),
    ) -> None:  # fmt: skip
        """A value that is not in the data: a typing mistake, or nobody yet?"""
        if _other_kind(values, want):
            some = " and ".join(
                str(v) if isinstance(v, bool) else text_of(v)
                for v in sorted(values, reverse=True)
            )
            raise InputError(f"{word}: {name} holds {some}, not {want!r}.")
        texts = [text_of(v) for v in values]
        if self.strict is not None and not quiet:
            if text_of(want) in self.strict.get(name, ()):
                return
            there = sorted(zip(texts, values, strict=True), key=lambda pair: pair[0])
            shown = [as_code(value) for _, value in there[:12]]
            raise InputError(
                f"{word}: {name} never holds {want!r}. It holds "
                f"{', '.join(shown) or 'nothing'}{', ...' * (len(texts) > 12)}. If "
                f"nobody has it yet, name it: levels={{{name!r}: "
                f"[{', '.join([*shown[:4], repr(want)])}]}}."
            )
        other = self.other
        if other is not None and name in other.names:
            if any(same_value(v, want) for v in other.codes(name)[1]):
                quiet, texts = True, []
        close = next((t for t in texts if _typing_mistake(t, text_of(want))), None)
        known = {text_of(v) for v in self.categories(name) or ()}
        if close is not None and text_of(want) not in known:
            if close in listed:
                return  # both are named, so it is another level that nobody has
            if any(text in listed for text in texts):
                warn(
                    f"{word}: {name} never holds {want!r}, so {so}. Did you mean "
                    f"{close!r}?"
                )
                return
            raise InputError(
                f"{word}: {name} never holds {want!r}. Did you mean {close!r}?"
            )
        if not quiet:
            more = ", ..." if len(texts) > 12 else ""
            warn(
                f"{word}: {name} never holds {want!r}, so {so}. "
                f"It holds {', '.join(map(repr, texts[:12])) or 'nothing'}{more}."
            )


def as_code(value: Any) -> str:
    """The value as a program writes it: ``'Y'``, but ``3`` for a number."""
    return repr(value) if isinstance(value, str | bool) else _plain(value)


def _plain(value: Any) -> str:
    text = text_of(value)
    return text if isinstance(value, int | float | np.number) else repr(text)


_FIRST = ("<", ">", "=", "!", "≤", "≥")
"""How a text begins that is meant as a rule."""


def native_frame(
    data: Data, rows: Sequence[Mapping[str, Any]], schema: Mapping[str, Any]
) -> Any:
    """Rows as a data frame of the library that the user has."""
    columns = {name: [row.get(name) for row in rows] for name in schema}
    own = nw.get_native_namespace(data.frame)
    if own.__name__ != "pandas":
        return nw.from_dict(columns, schema=schema, backend=own).to_native()
    # pandas has no empty whole number and no empty yes or no, and makes the text
    # "None" of an empty text
    kinds = {
        k: nw.Float64() if v == nw.Int64 and None in columns[k] else v
        for k, v in schema.items()
        if v != nw.String and not (v == nw.Boolean and None in columns[k])
    }
    frame = nw.from_dict(columns, backend=own)
    return frame.with_columns(nw.col(k).cast(v) for k, v in kinds.items()).to_native()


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


def as_list(value: Any) -> list[Any]:
    """One value, or several of them."""
    many = isinstance(value, list | tuple | set | frozenset)
    return [*value] if many else [value]


def can_meet(value: Any, want: Any) -> bool:
    """Would a record with this value meet ``want``? Nobody has the value yet.

    A value that is a condition itself, such as ``">=3"``, may meet it.
    """
    wants, value = as_list(want), plain(value)
    if isinstance(value, str) and value[:1] in _FIRST and value not in wants:
        return True
    unwanted = [_not_equal(one, [value]) for one in wants]
    if None not in unwanted:
        return not any(same_value(value, one) for one in unwanted)
    number = _number(value)
    for one in map(plain, wants):
        rules = _rules(one) if isinstance(one, str) else None
        if same_value(value, one) or (rules and number is not None and all(
            _SIGNS[sign](number, limit) for sign, limit in rules
        )):  # fmt: skip
            return True
    return False


def _as_rule(text: str) -> str | None:
    """What to write for ``"65 to 80"`` and ``"65+"``."""
    if found := _RANGE.fullmatch(text):
        return f">={found[1]}, <={found[2]}"
    found = _AND_MORE.fullmatch(text)
    return f">={found[1]}" if found else None


def _rules(text: str) -> list[tuple[str, float]] | None:
    out = []
    for part in text.split(","):
        found = _RULE.fullmatch(part)
        if found is None:
            return None
        out.append((found[1], float(found[2])))
    return out


def limits_of(text: str) -> list[tuple[str, str]] | None:
    """The signs and limits of ``">=65, <75"`` or of dates, as they are written."""
    for kind in (_RULE, _DATE_RULE):
        found = [kind.fullmatch(part) for part in text.split(",")]
        if None not in found:
            return [(m[1], m[2]) for m in found if m is not None]
    return None


def warn_every_number(name: str, wants: Sequence[Any], word: str) -> None:
    """``[">=39", "<=40"]`` means one or the other, and that is every number."""
    single = []
    for one in wants:
        rules = _rules(one) if isinstance(one, str) else None
        if rules and len(rules) == 1:
            single.append((*rules[0], one.strip()))
    for sign, low, above in single:
        for other, high, below in single:
            if sign[0] == ">" and other[0] == "<" and low < high:
                warn(
                    f"{word}: a list for {name} means one or the other, and every "
                    f"number is {above} or {below}. For the numbers between them write "
                    f'one text: "{above}, {below}".'
                )
                return


def _date_rules(text: str) -> list[tuple[str, str]] | None:
    """``">=2024-01-31"``. A number of four digits is a year only beside a date."""
    found = [_DATE_RULE.fullmatch(part) for part in text.split(",")]
    if None in found:
        return None
    return [
        (m[1], _two_digits(m[2].replace(" ", "T"))) for m in found if m is not None
    ]


def _two_digits(text: str) -> str:
    """``8:30`` is ``08:30``."""
    return f"0{text}" if text[1:2] == ":" else text


def _fits(text: str, sign: str, limit: str) -> bool | None:
    """Compare as much as the limit says. ``None``: the date says too little."""
    if not _ISO.fullmatch(text) and not _TIME.fullmatch(text):
        year = re.match(r"\d{4}", text)
        if year is None or year[0] == limit[:4]:
            return None
        text = year[0]
    size = min(len(text), len(limit))
    a, b = text[:size], limit[:size]
    if a == b and len(text) < len(limit):
        return None
    return {">=": a >= b, "<=": a <= b, ">": a > b, "<": a < b}[sign]


def _not_equal(want: Any, values: list[Any]) -> str | None:
    """``"N"`` for ``"!=N"``, if that is no value of the data itself."""
    if not isinstance(want, str) or not want.lstrip().startswith("!="):
        return None
    if any(same_value(v, want) for v in values):
        return None
    return want.strip()[2:].strip()


def _as_numbers(values: Iterable[Any]) -> Floats | None:
    try:
        return np.asarray([float(v) for v in values], np.float64)
    except (TypeError, ValueError):
        return None


def _as_dictionary(text: Any) -> str:
    """``sex == 'F'`` as this package reads it."""
    found = re.fullmatch(
        r"\s*(\w+)\s*(==|=|>=|<=|>|<|!=)\s*['\"]?([^'\"]+?)['\"]?\s*", str(text)
    )
    if found is None:
        return '{"sex": "F"}'
    sign = "" if found[2] in ("=", "==") else found[2]
    return f'{{"{found[1]}": "{sign}{found[3]}"}}'
