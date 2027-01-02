"""Read a data frame. Everything that is odd in real data is dealt with here."""

from __future__ import annotations

import datetime as dt
import decimal
import math
import re
from collections import Counter
from collections.abc import Collection, Hashable, Iterable, Mapping, Sequence
from difflib import SequenceMatcher
from typing import TYPE_CHECKING, Any

import narwhals.stable.v2 as nw
import numpy as np
from numpy.typing import NDArray

from ._date_columns import (
    DATE_RULE,
    DATES,
    ISO,
    TIMES,
    DateRules,
    Dates,
    are_times,
    date_rules,
    one_date,
)
from ._date_texts import NONE, WRONG, form_of
from ._errors import InputError, nearest, warn
from ._multiples import Limit, is_multiple, limits_in, multiple_in_words
from .stat._input import without_sas_zeros

if TYPE_CHECKING:
    from ._groups import Level, Rows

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
_SIGNS = {
    ">=": np.greater_equal,
    "<=": np.less_equal,
    ">": np.greater,
    "<": np.less,
}


class Found(list[Any]):
    """Values of the data themselves, not written by a user.

    Midnight of 9 March is one value here, and not the whole day.
    """


def is_frame(value: Any) -> bool:
    """Is this a table, and not a list of variable names?"""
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
        if isinstance(value, np.datetime64):  # .item() gives nanoseconds as a number
            value = value.astype("datetime64[us]")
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
        self.part_of: Data | None = None
        """All rows, if these are some of them. They say what a variable holds."""
        self.emptied: dict[str, tuple[list[Any], Codes]] = {}
        """What ``na_values=`` took out of each variable: the values, and for each row
        which of them stood there, -1 for none."""
        self.weighed: tuple[str, str, dict[str, list[Any]]] | None = None
        """The variable of ``weight=``, which is gone, the note on it, and the values
        that only rows with a count of 0 have."""
        self.short: tuple[Data, Codes] | None = None
        """With ``weight=``: the data as they came, and the row of each person."""
        if isinstance(native, Data):
            self.part_of = native.part_of
            labels, self.emptied = labels or native.labels, {**native.emptied}
            self.weighed, self.short = native.weighed, native.short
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
        self.whose: tuple[Rows, str] | None = None
        """In a figure: the subject of each row, and the variable that names it. None:
        the rows are the subjects themselves."""
        self.strict: Mapping[str, Collection[str]] | None = None
        """In a table, a value that nobody has stops, and does not only warn. These are
        the values that ``levels=`` names: they may be missing."""
        self._truth: dict[tuple[str, str], Mask] = {}
        """Which codes meet a limit that stands in the data, see `take_limits`."""
        self.limitless: dict[str, Mask] = {}
        """Rows with a value but without a limit, for the classes of a variable."""
        self.finished = False
        """Are these calculated numbers, and no measured values? See ``plain``."""
        self._lists: dict[str, list[Any]] = {}
        self._endless: set[str] = set()
        self._codes: dict[str, tuple[Codes, list[Any]]] = {}
        self._dates: dict[tuple[str, str], Dates] = {}
        self.classes: dict[str, tuple[Any, list[Level]]] = {}
        """What ``levels=`` said about a variable, and the levels that it gave."""

    # ---- columns

    def need(self, name: Any, word: str) -> str:
        """The variable, or an error that helps. ``word`` is what the user wrote."""
        if str(name) in self.names:
            return str(name)
        if self.weighed and self.weighed[0] == name:
            raise InputError(
                f"{word}: {name} is the weight= of this table, so it is no variable of "
                "it. Each row counts as often as it says."
            )
        raise InputError(
            f"{word}: there is no variable {name!r}. "
            + nearest(name, self.names, "The variables are")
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
        if name not in self._codes and self.short is not None:
            short, rows = self.short
            self.need(name, word)
            self._codes[name] = _repeated(short.codes(name, word), rows)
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
        """Free the memory of a variable that is not needed again."""
        self._codes.pop(name, None)
        self.classes.pop(name, None)
        for kind in (DATES, TIMES):
            self._dates.pop((name, kind), None)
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
        """Stop at a variable of text: "0.125" gets no decimals, and "12" no mean."""
        if self.is_number(name) or not (found := self.codes(name)[1]):
            return
        for value in found:
            if isinstance(value, bool) or _number(value) is None:
                raise InputError(
                    f"{word}: {name} must be numeric, but it holds {value!r}.{hint}"
                )
        raise InputError(
            f"{word}: {name} holds numbers as text. Convert the variable first."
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

    def unseen(self, name: str) -> list[Any]:
        """Numbers that only rows with a count of 0 have. A text has ``levels=``."""
        gone = self.weighed[2].get(name, []) if self.weighed else []
        return gone if gone and self.is_number(name) else []

    def is_number(self, name: str) -> bool:
        if self.frame[name].dtype.is_numeric():
            return True
        values = self.codes(name)[1]
        return bool(values) and all(
            isinstance(v, int | float) and not isinstance(v, bool) for v in values
        )

    def is_category(self, name: str) -> bool:
        """``category`` in pandas, ``Categorical`` or ``Enum`` in Polars."""
        return isinstance(self.frame[name].dtype, nw.Categorical | nw.Enum)

    def is_yes_no(self, name: str) -> bool:
        """True and False only."""
        values = self.codes(name)[1]
        return bool(values) and all(isinstance(v, bool) for v in values)

    def is_date(self, name: str) -> bool:
        values = self.codes(name)[1]
        return bool(values) and all(isinstance(v, dt.date) for v in values)

    def dates(self, name: str, kind: str = DATES) -> Dates:
        """The values of a variable as dates, or as times of the day."""
        if (name, kind) not in self._dates:
            self._dates[name, kind] = Dates.of(self.codes(name)[1], kind)
        return self._dates[name, kind]

    def holds(self, name: str) -> str | None:
        """``DATES`` or ``TIMES``, also as text. ``None``: the variable has others."""
        if self.part_of is not None:
            return self.part_of.holds(name)
        if not self.codes(name)[1] or self.is_number(name):
            return None
        kinds = (kind for kind in (DATES, TIMES) if self.dates(name, kind).known)
        return next(kinds, None)

    def in_full(self, name: str, want: Any) -> Any:
        """One date without a sign means all of its day, month, year, hour or minute.

        In a variable of dates ``"2024-03"`` is ``">=2024-03, <=2024-03"``. Where each
        value is a day, a day stays one value. Everything else stays what it is.
        """
        found = one_date(want)
        if found is None or self.holds(name) != found[1]:
            return want
        text, kind = found
        if kind == DATES and len(text) == 10 and self.dates(name).are_days:
            return text
        return f">={text}, <={text}"

    def declared(self, name: str) -> Sequence[Any] | None:
        """The order that the variable itself brings.

        ``.astype("category")`` sorts from A to Z, and that is an order only if the
        variable says so.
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
        """All values that the variable could have, if it says so."""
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
        out = Data(self.frame.filter(mask.tolist()).to_native(), self.labels)
        out.part_of = self.part_of or self
        out.emptied = {k: (x, at[mask]) for k, (x, at) in self.emptied.items()}
        out.weighed = self.weighed
        return out

    def chosen(self, rows: Any) -> Data:
        """The rows of ``where=``."""
        out = self.keep(self.where(rows))
        if out is not self:
            out.before = (self, rows)
        return out

    def where(self, rows: Any, word: str = "where=", tell: bool = True) -> Mask:
        """Which rows fulfil ``{"SEX": "F", "AGE": ">=65"}``: all must be true.

        ``tell``: warn of rows without a limit. A table has a note on them.
        """
        out = np.ones(self.count, bool)
        if rows is None:
            return out
        if not isinstance(rows, Mapping):
            raise InputError(
                f"{word} is a dictionary: write {word}{_as_dictionary(rows)}, not "
                f"{rows!r}."
            )
        hits = {
            name: self._matches(self.need(name, word), want, word)
            for name, want in rows.items()
        }
        for one in hits.values():
            out &= one
        for name, want in rows.items():
            if (lost := self.without_limit(name, want, word)) is not None:
                for other, one in hits.items():
                    lost &= one | (other == name)
                self._tell_lost(name, want, int(lost.sum()), word, tell)
        return out

    def _tell_lost(
        self, name: str, want: Any, count: int, word: str, tell: bool
    ) -> None:
        if not count:
            return
        columns = " or ".join(self.limits_of(name, want, word))
        rows, is_ = f"{count} row{'' if count == 1 else 's'}", count == 1
        if word not in ("where=", "below_lloq_where=", "rows=", ""):
            raise InputError(
                f"{word}: {rows} with a value of {name} {'has' if is_ else 'have'} "
                f"no {columns}, so nobody knows whether {want!r} is true. Fill the "
                "limit, or leave these rows out."
            )
        if tell:
            warn(
                f"{word}: {rows} without {columns} {'is' if is_ else 'are'} not "
                f"counted, because {want!r} needs it."
            )

    def limits_of(self, name: str, want: Any, word: str = "where=") -> list[str]:
        """The variables that hold the limits of a condition."""
        found = [
            rule.column for one in as_list(want)
            for rule in self._limits(name, one, word) if rule.column
        ]  # fmt: skip
        return [*dict.fromkeys(found)]

    def _limits(self, name: str, want: Any, word: str) -> list[Limit]:
        text = not self.is_number(name) and any(
            _number(v) is None for v in self.codes(name, word)[1]
        )
        return limits_in(want, self.names, name, word, text)

    def without_limit(self, name: str, want: Any, word: str = "where=") -> Mask | None:
        """The rows that do not count, because their limit is not known."""
        found = [self._by_limit(name, one, word) for one in as_list(want)]
        if not any(found):
            return None
        lost = np.any([one[1] for one in found if one], axis=0)
        out: Mask = lost & ~self._matches(name, want, word)
        return out

    def _by_limit(self, name: str, want: Any, word: str) -> tuple[Mask, Mask] | None:
        """``">3*ANRHI"``: who meets it, and who has a value but no limit."""
        if not isinstance(want, str) or not {*want} & {"*", "<", ">"}:
            return None
        if any(same_value(v, want) for v in self.codes(name, word)[1]):
            return None
        if not (rules := self._limits(name, want, word)):
            return None
        for one in dict.fromkeys([name, *self.limits_of(name, want, word)]):
            self.no_text(one, word)
        x = self.floats(name, word)
        yes, lost = ~np.isnan(x), np.zeros(self.count, bool)
        for rule in rules:
            own = self.floats(rule.column, word) if rule.column else None
            yes &= rule.holds(x, own)
            lost |= False if own is None else np.isnan(own)
        return yes, lost & ~np.isnan(x)

    def take_limits(self, levels: Mapping[str, Any]) -> None:
        """Classes such as ``{"High": ">3*ANRHI"}``: 50 is high only beside 10.

        So 50 gets a code for each answer, and stands twice among the values.
        """
        for name, said in levels.items():
            if name not in self.names or isinstance(said, str):
                continue
            many = said.values() if isinstance(said, Mapping) else said
            wants = [x for one in many for x in as_list(one) if isinstance(x, str)]
            found = {x: self._by_limit(name, x, "levels=") for x in wants}
            pairs = {x: one for x, one in found.items() if one}
            if not pairs:
                continue
            codes, values = self.codes(name)
            rows = np.stack([codes, *(yes for yes, _ in pairs.values())])
            kinds, new = np.unique(rows, axis=1, return_inverse=True)
            empty = int((kinds[0] < 0).sum())  # first, and one column at most
            own = new.ravel() - empty, [values[c] for c in kinds[0][empty:]]
            self._codes = {**self._codes, name: own}
            for x, hits in zip(pairs, kinds[1:], strict=True):
                self._truth = {
                    **self._truth, (name, x): np.append(hits[empty:] > 0, False)
                }  # fmt: skip
            lost = np.any([one[1] for one in pairs.values()], axis=0)
            self.limitless = {**self.limitless, name: lost}

    def _matches(self, name: str, want: Any, word: str) -> Mask:
        if isinstance(want, Mapping):
            raise InputError(
                f"{word}: write a value or a list for {name}, not a dictionary."
            )
        codes, values = self.codes(name, word)
        if isinstance(want, Found):
            own = [self._hits(name, one, values, word, own=True) for one in want]
            return np.any([np.zeros(len(values) + 1, bool), *own], axis=0)[codes]
        by_limit = [self._by_limit(name, one, word) for one in as_list(want)]
        if any(by_limit):
            self.without(name, want, word)  # stops a list with "!="
            out = np.zeros(self.count, bool)
            for one, found in zip(as_list(want), by_limit, strict=True):
                out |= found[0] if found else self._matches(name, [one], word)
            return out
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
        for one in map(plain, wants):
            if exact and one is not None:  # ["<5"] is this text, and no limit
                same = [same_value(v, one) for v in values]
                new = not any(same)
                dates = (new or one_date(one) is not None) and self.holds(name)
                if not dates and not (new and isinstance(one, str) and date_rules(one)):
                    if new:
                        self._never(name, one, values, word, False, so)
                    hit[:-1] |= same
                    continue
            hit |= self._hits(name, one, values, word, so=so)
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
        """Is ``"<5"`` in a text variable a limit, or the text? The user must say it."""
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
        rule = self.in_full(name, text)
        if rules := date_rules(rule):
            out = self._after(name, rules, values, word, text, stays=True)
        else:
            out[:-1] = [same_value(v, rule) for v in values]
        if not out.any():
            self._never(name, text, values, word, False, "nothing is excluded")
        return out

    def _after(
        self, name: str, rules: DateRules, values: list[Any], word: str,
        said: Any = None, stays: bool = False,
    ) -> Mask:  # fmt: skip
        """Which dates or times fulfil the rules? Text: 2024-01-31, or 08:30.

        ``said``: the one date that the user wrote. ``stays``: these values are left
        out, so what cannot be compared stays in.
        """
        clock = are_times(rules)
        kind, form = ("time", "08:30") if clock else ("date", "2024-01-31")
        for sign, limit in rules:
            if not clock and form_of(limit).state == WRONG:
                raise InputError(
                    f"{word}: there is no date {limit!r}. Write a real date, for "
                    f'example "{sign}{form}".'
                )
        dates = self.dates(name, TIMES if clock else DATES)
        hits, unclear = dates.meet(rules)
        wrong = [text_of(values[i]) for i in np.flatnonzero(dates.wrong)]
        known = self.holds(name) == (TIMES if clock else DATES)
        if not known and 2 * len(wrong) > len(values):
            raise InputError(
                f"{word}: this rule needs a variable of {kind}s, but {name} holds "
                f"{wrong[0]!r}. A {kind} as text has the form {form}."
            )
        if wrong and not stays:
            one = len(wrong) == 1
            more = ", ..." if len(wrong) > 3 else ""
            warn(
                f"{word}: {len(wrong)} value{'' if one else 's'} of {name} "
                f"{'is' if one else 'are'} no valid {kind} "
                f"({', '.join(map(repr, wrong[:3]))}{more}) and "
                f"{'is' if one else 'are'} excluded."
            )
        if parts := [text_of(values[i]) for i in np.flatnonzero(unclear)]:
            one = len(parts) == 1
            more = ", ..." if len(parts) > 3 else ""
            limit = "the limit" if said is None else as_code(said)
            what = ("stays in" if one else "stay in") if stays else (
                "is left out" if one else "are left out"
            )  # fmt: skip
            warn(
                f"{word}: {len(parts)} value{'' if one else 's'} of {name} "
                f"{'is' if one else 'are'} only a part of a {kind} "
                f"({', '.join(map(repr, parts[:3]))}{more}) and cannot be compared "
                f"with {limit}. {'It' if one else 'They'} {what}."
            )
        return np.append(hits, False)

    def _hits(
        self, name: str, want: Any, values: list[Any], word: str, quiet: bool = False,
        so: str = "the count is 0", listed: Collection[str] = (), own: bool = False,
    ) -> Mask:  # fmt: skip
        """For each different value, and last for "no value": is it meant?

        ``listed``: the other levels, if this is one of several. ``own``: ``want`` is a
        value of the data itself.
        """
        out = np.zeros(len(values) + 1, bool)
        if want is None:
            out[-1] = True
            return out
        if (name, want) in self._truth:
            return self._truth[name, want]
        said, signed = want, isinstance(want, str) and want.lstrip()[:1] in _FIRST
        if not own and not signed:
            want = self.in_full(name, want)
            if isinstance(want, str) and want != said and (days := date_rules(want)):
                out = self._after(name, days, values, word, said)
                if not quiet and not out.any():
                    self._never(name, said, values, word, quiet, so, listed)
                return out
        out[:-1] = [same_value(v, want) for v in values]
        if own or out.any():
            return out
        if signed and (columns := self.limits_of(name, want, word)):
            raise InputError(
                f"{word}: {want!r} for {name} takes its limit from {columns[0]}. That "
                "works in the rows and columns of a table, and not here. Calculate a "
                "variable with the classes first."
            )
        if signed:
            return self._by_rule(name, want, values, word, quiet, so, listed)
        self._check_is_date(name, said, values, word)
        if isinstance(want, str) and self.is_number(name):
            if rule := _as_rule(want):
                raise InputError(
                    f"{word}: {name} holds numbers, and {want!r} is a text. Write "
                    f"{rule!r}."
                )
        self._never(name, said, values, word, quiet, so, listed)
        return out

    def _by_rule(
        self, name: str, want: str, values: list[Any], word: str, quiet: bool,
        so: str, listed: Collection[str],
    ) -> Mask:  # fmt: skip
        """The values that meet ``">=65"`` or ``">=2024-01-31"``."""
        out = np.zeros(len(values) + 1, bool)
        rules, days, kind = _rules(want), date_rules(want), self.holds(name)
        numbers = None if kind or not rules else _as_numbers(values)
        iso = days and values and all(ISO.fullmatch(str(v).strip()) for v in values)
        if kind or (numbers is None and iso):
            rules = None  # 2024 is a year here
        if rules and numbers is not None:
            ok = np.ones(len(values), bool)
            for sign, limit in rules:
                ok &= _SIGNS[sign](numbers, limit)
            out[:-1] = ok
            return out
        # "<65" beside "65-80" is a class that nobody has yet, beside "Y" a mistake.
        if quiet and not kind and any(text_of(v)[:1] in _FIRST for v in values):
            self._never(name, want, values, word, quiet, so, listed)
            return out
        if rules:
            raise InputError(
                f"{word}: {want!r} needs a numeric variable, "
                f"but {name} is text and holds {values[0]!r}. For exactly this "
                f"text write [{want!r}]."
            )
        if days:
            return self._after(name, days, values, word)
        if kind:
            one, two = _RULES_OF[kind]
            raise InputError(
                f"{word}: {want!r} is no rule for {name}. Write for example "
                f"{one!r}, or {two!r}."
            )
        if self.is_number(name):
            raise InputError(
                f"{word}: {want!r} is no rule for {name}. Write for example "
                "'>=65', or '>=18, <65'. A rule needs a number."
            )
        self._never(name, want, values, word, quiet, so, listed)
        return out

    def _check_is_date(
        self, name: str, want: Any, values: list[Any], word: str
    ) -> None:
        """Nobody has ``"01/02/2024"`` or ``"March"`` in a variable of dates, ever."""
        kind, found = self.holds(name), one_date(want)
        if kind is None or (found and found[1] == kind):
            return
        what = "none" if found is None else f"a {found[1][:-1]}"
        if found is None:
            if isinstance(want, dt.date | dt.time):  # more exact than a second
                return
            real = values and all(isinstance(v, dt.date | dt.time) for v in values)
            like = isinstance(want, str) and (
                form_of(want).name != NONE if kind == DATES else want[:1].isdigit()
            )
            if not real and (not like or text_of(want) in self._categories(name)):
                return  # a text beside the dates, such as "Ongoing"
        raise InputError(
            f"{word}: {name} holds {kind}, and {as_code(want)} is {what}. Write for "
            f"example {_RULES_OF[kind][0][2:]!r}."
        )

    def _categories(self, name: str) -> set[str]:
        return {text_of(v) for v in self.categories(name) or ()}

    def _never(
        self, name: str, want: Any, values: list[Any], word: str, quiet: bool,
        so: str = "the count is 0", listed: Collection[str] = (),
    ) -> None:  # fmt: skip
        """A value that is not in the data: a typing mistake, or nobody yet?"""
        if any(same_value(want, one) for one in self.emptied.get(name, ((),))[0]):
            raise InputError(
                f"{word}: {as_code(want)} of {name} is a missing value, because "
                "na_values= says so. For the missing values write None."
            )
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
        known = self._categories(name)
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


def _repeated(column: tuple[Codes, list[Any]], rows: Codes) -> tuple[Codes, list[Any]]:
    """The codes of these rows. A value without a row goes."""
    codes, values = column[0][rows], column[1]
    here = np.bincount(codes + 1, minlength=len(values) + 1)[1:] > 0
    place = np.append(np.where(here, np.cumsum(here) - 1, -1), -1)
    return place[codes], [v for v, one in zip(values, here, strict=True) if one]


def as_code(value: Any) -> str:
    """The value as a program writes it: ``'Y'``, but ``3`` for a number."""
    return repr(value) if isinstance(value, str | bool) else _plain(value)


def _plain(value: Any) -> str:
    text = text_of(value)
    return text if isinstance(value, int | float | np.number) else repr(text)


_RULES_OF = {
    DATES: (">=2024-01-31", ">=2024-01-01, <2024-07-01"),
    TIMES: (">=08:30", ">=08:00, <12:00"),
}
"""Two rules to show in a message."""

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
    """Every variable needs its own name, and it must be text."""
    if not hasattr(native, "loc") or not hasattr(native, "columns"):
        return native  # only pandas allows anything else
    names = [*native.columns]
    texts = [str(n) for n in names]
    if len(set(texts)) < len(texts):
        twice = next(t for t in texts if texts.count(t) > 1)
        raise InputError(
            f"The data have two variables {twice!r}. Give every variable its own name."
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
    if any(map(is_multiple, wants)):
        return True  # nobody knows the limit of a record that is not there
    for one in map(plain, wants):
        rules = _rules(one) if isinstance(one, str) else None
        if same_value(value, one) or (rules and number is not None and all(
            _SIGNS[sign](number, limit) for sign, limit in rules
        )) or _day_can_meet(value, one):  # fmt: skip
            return True
    return False


def _day_can_meet(value: Any, want: Any) -> bool:
    """Can a day, month or time that is planned meet ``">=2024-01-31"``?"""
    found = one_date(value)
    rules = date_rules(want) if isinstance(want, str) else None
    if found is None or not rules or (found[1] == TIMES) != are_times(rules):
        return False
    return any(mask.any() for mask in Dates.of([found[0]], found[1]).meet(rules))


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
    for kind in (_RULE, DATE_RULE):
        found = [kind.fullmatch(part) for part in text.split(",")]
        if None not in found:
            return [(m[1], m[2]) for m in found if m is not None]
    if not is_multiple(text):
        return None
    parts = [(multiple_in_words(x), _RULE.fullmatch(x)) for x in text.split(",")]
    return [own or (m[1], m[2]) for own, m in parts if own or m]  # type: ignore[index]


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
