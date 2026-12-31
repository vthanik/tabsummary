"""``texts=``: the words of the user for any text of a figure.

A figure is drawn twice. The first time only collects its texts, because a text that
stands there as a whole must change only as a whole. The second time every text is
measured as it will print, and `put_in` changes those that were drawn.
"""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING, Any

from .. import _texts
from .._errors import InputError

if TYPE_CHECKING:
    from ._base import Draft


@dataclass
class _Now:
    """What happens to the texts of the figure that is made now."""

    seen: list[str] = field(default_factory=list)
    changes: Sequence[_texts.Texts] | None = None
    """``None``: only look."""
    done: set[str] = field(default_factory=set)
    """Texts that are the words of the user already."""


_NOW: ContextVar[_Now | None] = ContextVar("texts", default=None)


def of_tables(given: Iterable[Any]) -> list[dict[str, str]]:
    """``.texts()`` of a table, or of the subjects, that the figure is made from."""
    out: list[dict[str, str]] = []
    for one in given:
        look = getattr(one, "_look", None)
        for step in getattr(look, "steps", ()):
            if step.kind in _texts.KINDS and (said := dict(step.what)) not in out:
                out.append(said)
    return out


def decimal_mark(given: Iterable[Any]) -> str | None:
    """That of the table, or of the subjects, that the figure is made from."""
    looks = [look for one in given if (look := getattr(one, "_look", None))]
    return next(filter(None, (look.decimal_mark for look in looks)), None)


@contextmanager
def looking() -> Iterator[list[str]]:
    now = _Now()
    token = _NOW.set(now)
    try:
        yield now.seen
    finally:
        _NOW.reset(token)


@contextmanager
def changing(
    own: Any, soft: Sequence[Mapping[str, str]], seen: Sequence[str]
) -> Iterator[None]:
    """``own``: ``texts=`` of this figure, where every text must be there."""
    changes = []
    for said in soft:
        changes.append(_texts.Texts(said, seen))
        seen = [*map(changes[-1], seen)]
    if own is not None:
        said = _texts.check(own, "texts=")
        for new in said.values():
            if new in said and said[new] != new:
                raise InputError(
                    f"texts=: {new!r} is a new text and also one to change. To give "
                    "groups other names, write levels=."
                )
        changes.append(_texts.Texts(said, seen))
        changes[-1].check("texts=")
    token = _NOW.set(_Now(changes=changes))
    try:
        yield
    finally:
        _NOW.reset(token)


def wanted() -> bool:
    return _NOW.get() is not None


def printed(text: str) -> str:
    """The text as it will print."""
    now = _NOW.get()
    if now is None or now.changes is None or text in now.done:
        return text
    new = text
    for change in now.changes:
        new = change(new)
    if new != text:
        now.done.add(new)
    return new


def new(text: str) -> str:
    """The same for a text that is drawn now, so the user can write it as a key."""
    now = _NOW.get()
    if now is not None and text not in now.done:
        now.seen.append(text)
    return printed(text)


def joined(name: str, rest: str) -> str:
    """A name and what follows it, such as its number.

    The user can write the name as a key, or all of it. An empty name takes the rest
    with it.
    """
    whole = f"{name}{rest}"
    if (told := new(whole)) != whole:
        return told
    text = f"{own}{rest}" if (own := new(name)) else ""
    if text != whole and (now := _NOW.get()) is not None:
        now.done.add(text)
    return text


def cut(text: str, lines: list[str]) -> list[str]:
    """This text was cut into these lines. They are not changed again."""
    now = _NOW.get()
    if now is not None and lines != [text]:
        now.seen.append(text)
        now.done |= {*lines, "\n".join(lines)}
    return lines


def put_in(draft: Draft) -> None:
    """Change every text that was drawn. Without changes: only collect them."""
    from matplotlib.text import Text

    draft.sections = [
        replace(
            one, title=new(one.title), heads=tuple(map(new, one.heads)),
            entries=tuple(
                replace(e, label=new(e.label), cells=tuple(map(new, e.cells)))
                for e in one.entries
            ),
        )
        for one in draft.sections
    ]  # fmt: skip
    draft.notes = [text for text in map(new, draft.notes) if text]
    for page in draft.pages:
        ticks = set()
        for axis in (
            a
            for ax in page.axes
            for one in (ax, *ax.child_axes)
            for a in (one.xaxis, one.yaxis)
        ):
            marks = axis.get_majorticklabels() if axis.get_visible() else []
            ticks |= {id(one) for one in marks}
            old = [one.get_text() for one in marks]
            if any(old) and (texts := [*map(new, old)]) != old:
                axis.set_ticklabels(texts)
        for one in page.findobj(Text):
            if id(one) not in ticks and (text := one.get_text()):
                one.set_text(new(text))
