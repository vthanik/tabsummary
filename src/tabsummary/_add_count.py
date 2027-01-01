"""The rows of ``.add_count()``: how many subjects."""

from __future__ import annotations

from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

import numpy as np

from ._arrange import (
    ACROSS,
    EVERYBODY,
    JUST_N,
    KNOWN,
    RECORD,
    SHARES,
    WHOLE,
    WORDS,
    Arranged,
    Body,
    Leaf,
    Line,
    Pairs,
    RowStep,
    Side,
    level_of,
)  # fmt: skip
from ._board import Have
from ._cells import EMPTY, MISSING, Chosen, Records
from ._compare import Source
from ._compared import units_from
from ._data import Codes, Mask, text_of
from ._errors import InputError, nearest
from ._explain import Behind, in_words
from ._groups import JOINED, SINGLE, Level, kinds_of, many, natural
from ._order import least_of, least_text
from ._words import CUMULATIVE, Pattern, Slot, ci, joined_name


@dataclass(frozen=True)
class Count(RowStep):
    """``.add_count()``."""

    variables: tuple[str, ...]
    label: str | None
    stats: tuple[Pattern, ...]
    where: Mapping[str, Any] | None = None
    percent_of: str = WHOLE
    at_risk: Mapping[str, Mapping[str, Any]] = field(default_factory=dict)
    at_least: Any = None
    sort: str | None = None
    adds_whole: bool = False
    """Does the table write n/N, because 100 % is not N? The user did not ask for it."""

    def printed_in(self, table: Arranged) -> Count:
        other = self.percent_of != WHOLE or table.differs
        if not other or table.shows_whole:
            return self
        return replace(self, stats=tuple(map(_with_whole, self.stats)), adds_whole=True)

    @property
    def tells_size(self) -> bool:
        return super().tells_size and not self.adds_whole

    @property
    def by_value(self) -> bool:  # type: ignore[override]
        return bool(self.variables)

    @property
    def blocks(self) -> int:
        return 1 if self.variables else 0

    @property
    def kinds(self) -> frozenset[str]:  # type: ignore[override]
        return frozenset({"share", "table"} if self.variables else {"share"})

    def lines(self, body: Body, scope: Pairs) -> list[Line]:
        return _Counted(body, self, scope).lines()


class _ByColumn(dict[str, float]):
    def __missing__(self, key: str) -> float:
        raise InputError(
            f"at_least=: there is no column {key!r}. "
            + nearest(key, self, "The columns are")
        )


@dataclass(frozen=True)
class Facts:
    """What a function in ``at_least=`` gets: ``row.percent["Drug"]``."""

    label: str
    n: Mapping[str, float]
    percent: Mapping[str, float]


@dataclass(frozen=True)
class Condition:
    """A value of a variable: one row of ``add_count("AEBODSYS")``."""

    name: str
    label: str
    rows: Level
    kind: str = SINGLE


# ---- add_count


class _Counted:
    """The rows of one ``add_count()`` in one section."""

    kind = "count"
    """What ``.numbers`` calls them."""

    def __init__(self, body: Body, step: Count, scope: Pairs) -> None:
        self.body, self.step, self.scope = body, step, scope
        self.table, self.records = body.table, body.records
        splits = [body.table.subjects_only(leaf.splits) for leaf in body.leaves]
        self.groups = [
            pairs
            for pairs in dict.fromkeys(splits)
            if all(self.table.cut(self.records, *p).kind == SINGLE for p in pairs)
        ] or [()]
        """The treatments. A total takes no part in ``at_least=`` and ``sort=``."""
        self.only_events = {s.base for p in step.stats for s in p.slots} == {"events"}

    def lines(self) -> list[Line]:
        step, name = self.step, self.table.same is None and not self.table.across
        beside = len(step.stats) == 1 and not step.stats[0].listed
        said = step.stats[0] if name and beside else None

        def named(label: str) -> str:
            if said is None or label.lower() == said.label(level_of(said)).lower():
                return label
            return joined_name(label, said, level_of(said))

        if not step.variables:
            line = self._line(str(step.label), ())
            line.said, line.label = line.label, named(line.label)
            return [line]
        if step.percent_of == KNOWN and self.body.is_absent(
            step.variables[0], self.scope
        ):
            return []  # a change does not exist at baseline
        for variable in step.variables:
            for text in self.records.notes_of(variable):
                self.table.note(text)
        self._note_least()
        found = self._levels((), 0)
        if not self.body.headed or not found:
            return found
        label, own = step.name(self.records), self._source_of_levels()
        head = Line(named(label), kind="heading", said=label, below=found)
        head.source = own
        if label:
            return [head]
        found[0].unseen = head
        if self.body.unsaid is None:
            for line in found:
                line.said, line.label = line.said or line.label, named(line.label)
        return found

    # ---- which rows

    def _levels(self, above: tuple[Condition, ...], depth: int) -> list[Line]:
        """The rows of a variable, with those of the next one below them."""
        name = self.step.variables[depth]
        limited = self._limited
        last = depth == len(self.step.variables) - 1
        shown: list[tuple[Condition, list[Line]]] = []
        for one in self._conditions(name, above):
            path = (*above, one)
            always = self._always(name, one, above)
            if not always and not any(self._n(path, g) for g in self._all_groups):
                self._note_not_at_risk(one.label, path)
                continue
            if one.kind == EMPTY and self.step.percent_of == KNOWN:
                continue
            inner = not last and self._applies(self.step.variables[depth + 1], path)
            below = self._levels(path, depth + 1) if inner else []
            if self.step.at_least is not None and depth <= limited:
                by_inner = inner and depth < limited
                if not (below if by_inner else self._is_frequent(path)):
                    continue
            shown.append((one, below))
        self._check_once(name, above, [one for one, _ in shown])
        if last or name not in self.records.levels:  # levels= is the order of a class
            shown.sort(key=lambda pair: self._weight(pair[0], (*above, pair[0])))
        out: list[Line] = []
        before: list[Condition] = []
        for one, below in shown:
            before.append(one)
            line = self._line(one.label, (*above, one), [*before])
            line.below += below
            line.kind = "level" if last else "outer"
            line.kind = "missing" if one.kind == EMPTY else line.kind
            line.at = name, one.label
            out.append(line)
        return out

    def _applies(self, name: str, above: tuple[Condition, ...]) -> bool:
        """Has anybody on the page with the value above a value of this column?

        The reason why somebody stopped says nothing about those who completed. If the
        page has nobody with the value above, the whole table says it. A row for the
        empty value that the user wrote in levels= prints always.
        """
        levels = self.records.levels_of(name)
        if self.records.is_listed(name) and any(one.hits[-1] for one in levels):
            return True
        known = self.records.codes(name)[0] >= 0
        for scope in (self.body.page, ()):
            at = self._chosen(above, (), scope, filtered=False).at
            if len(at):
                return bool(known[at].any())
        return True

    @property
    def _limited(self) -> int:
        """The variable that ``at_least=`` limits: the term, not its highest grade."""
        ranks = self.records.ranks
        names = self.step.variables
        own = [i for i, name in enumerate(names) if ranks.get(name) is None]
        return own[-1] if own else len(names) - 1

    @property
    def _all_groups(self) -> list[Pairs]:
        """Every column of subjects, also the total."""
        return [
            *dict.fromkeys(self.table.subjects_only(x.splits) for x in self.body.leaves)
        ]

    def _conditions(
        self, name: str, above: tuple[Condition, ...]
    ) -> Iterator[Condition]:
        codes = self.records.codes(name, "add_count()")[0]
        at = self._chosen(above).at
        here = np.unique(codes[at])
        listed = self.records.is_listed(name)
        subject = self.records.of_subject(name)
        levels = self.records.levels_of(name)
        split = dict(self.scope).get(name)  # the page of the women has no row of men
        for one, (kind, _) in zip(levels, kinds_of(levels), strict=True):
            if split not in (None, one.label):
                continue
            if listed or subject or one.hits[here].any():
                yield Condition(name, one.label, one, kind)
        if split in (None, MISSING) and not any(one.hits[-1] for one in levels):
            empty = self.records.no_value(name)
            here = self.body.chosen((), self.step.where).at if subject else at
            if empty[here].any():
                yield Condition(name, empty.label, empty, EMPTY)

    def _always(self, name: str, one: Condition, above: Sequence[Condition]) -> bool:
        """Does this row print without a subject too?"""
        records = self.records
        if one.kind == EMPTY and not records.of_subject(name):
            return False
        if above and records.of_subject(name):  # a country stands in its region only
            rows = np.flatnonzero(records.kept)
            for cond in (one, *above):
                rows = rows[cond.rows[rows]]
            return len(rows) > 0
        if records.is_listed(name):
            return True
        return records.of_subject(name) and not self.step.where

    def _is_frequent(self, path: tuple[Condition, ...]) -> bool:
        least = self.step.at_least
        n = {_name(g): self._n(path, g) for g in self.groups}
        whole = {_name(g): self._base(path, g) for g in self.groups}
        if callable(least):
            share = {k: 100 * v / whole[k] if whole[k] else 0.0 for k, v in n.items()}
            try:
                facts = Facts(path[-1].label, _ByColumn(n), _ByColumn(share))
                return bool(least(facts))
            except (AttributeError, TypeError) as error:
                raise InputError(
                    f"at_least=: your function stopped: {error}. A row has row.label, "
                    'row.n["Drug"] and row.percent["Drug"].'
                ) from error
        found = least_of(least)
        assert found is not None
        limit, percent = found
        if percent:
            return any(whole[k] and 100 * n[k] >= limit * whole[k] for k in n)
        return any(v >= limit for v in n.values())

    def _note_least(self) -> None:
        least, names = self.step.at_least, self.step.variables
        if least is None:
            return
        if callable(least):
            self.table.note("Only some of the rows are shown.")
            return
        where = " in any group" if self.groups != [()] else ""
        term = self.records.label(names[self._limited])
        rows = f"{term}: rows" if len(names) > 1 else "Rows"
        self.table.note(f"{rows} with at least {least_text(least)}{where} are shown.")

    def _weight(self, one: Condition, path: tuple[Condition, ...]) -> Any:
        """The place of a row. Python keeps the order of equal ones."""
        sort = self.step.sort
        if sort is None:
            return one.kind == EMPTY, 0
        if sort == "frequency":
            size = sum(self._often(path, g) for g in self.groups)
        else:
            size = self._often(path, self._group_named(sort))
        return one.kind == EMPTY, -size

    def _often(self, path: tuple[Condition, ...], splits: Pairs) -> int:
        """What ``sort=`` compares: what the reader sees, subjects or events."""
        if self.only_events:
            return len(self._rows(path, splits))
        return self._n(path, splits)

    def _group_named(self, label: str) -> Pairs:
        exact = [g for g in self._all_groups if label == _name(g)]
        found = exact or [g for g in self._all_groups if g and label == g[-1][1]]
        if len(found) == 1:
            return found[0]
        if found:
            some = " or ".join(repr(_name(g)) for g in found[:3])
            raise InputError(
                f"sort=: {label!r} stands below several headings. Write one of them: "
                f"{some}."
            )
        raise InputError(
            f'sort=: write "frequency" or a heading of the table, not {label!r}. '
            + nearest(label, map(_name, self._all_groups), "The headings are")
        )

    # ---- numbers

    def _chosen(
        self, path: Sequence[Condition], splits: Pairs = (),
        scope: Pairs | None = None, filtered: bool = True,
    ) -> Chosen:  # fmt: skip
        """``filtered=False``: without the condition of the row, for its 100 %."""
        pairs = (self.scope if scope is None else scope) + splits
        where = self.step.where if filtered else None
        key = ("path", id(self.step), pairs, tuple(id(c) for c in path), filtered)
        kept = self.body.kept
        if key not in kept:
            found = self.body.chosen(pairs, where)
            ranked = False
            for one in path:  # below the highest grade only its own records count
                found = found.then(one.rows) if ranked else found.and_(
                    one.name, one.rows)  # fmt: skip
                ranked |= self.records.ranks.get(one.name) is not None
            kept[key] = found, path  # the path stays, so that its id is not used again
        out: Chosen = kept[key][0]
        return out

    def _subjects(self, path: Sequence[Condition], splits: Pairs) -> Any:
        """The subjects of a cell, only those at risk."""
        found = self._chosen(path, splits).subjects
        risk = self._risk(path)
        return found if risk is None else found[risk[found]]

    def _n(self, path: Sequence[Condition], splits: Pairs) -> int:
        return len(self._subjects(path, splits))

    def _without_ranked(self, pairs: Pairs) -> Pairs:
        """100 % is no matter of the highest grade: it is chosen in each row again."""
        ranks = self.records.ranks
        return tuple(p for p in pairs if ranks.get(p[0]) is None)

    def _base(self, path: Sequence[Condition], splits: Pairs) -> int:
        """The number of subjects that is 100 %."""
        return len(self._whole(path, splits))

    def _everybody(self, splits: Pairs, path: Sequence[Condition] = ()) -> Codes:
        """The subjects of a column on this page, in this section.

        ``path``: only those who stand in these rows, also without a record.
        """
        pairs, kept = self.table.subjects_only(self.scope + splits), self.table.kept
        rows = self._own_of_subjects(path)
        key = ("everybody", id(self.records.people), pairs, rows)
        if key not in kept:  # each row of the table asks again
            who = self.table.who(pairs) & self._who_in(rows)
            kept[key] = np.unique(self.records.people.subject[who])
        found: Codes = kept[key]
        return found

    def _own_of_subjects(self, path: Sequence[Condition]) -> Pairs:
        """The rows above and this one that say who somebody is, such as the sex."""
        table = self.table
        return tuple((x.name, x.label) for x in path if table.is_subject(x.name))

    def _who_in(self, rows: Pairs) -> Mask:
        """The rows of the subject data with these values."""
        out = np.ones(self.records.table.count, bool)
        for name, label in rows:
            out &= self.records.cuts(name, "percent_of=")[label].who
        return out

    def _whole(self, path: Sequence[Condition], splits: Pairs) -> Codes:
        """The subjects that are 100 %, only those at risk."""
        found, risk = self._whole_of(path, splits), self._risk(path)
        return found if risk is None else found[risk[found]]

    def _whole_of(self, path: Sequence[Condition], splits: Pairs) -> Codes:
        of, table = self.step.percent_of, self.table
        pairs = self.scope + splits
        if of == WHOLE:
            return self._everybody(splits)
        if of == RECORD:
            return self.body.chosen(self._without_ranked(pairs), None).subjects
        if of == KNOWN:
            last = path[-1].name
            known = self.records.codes(last)[0] >= 0
            scope, own = map(self._without_ranked, (self.scope, splits))
            return self._chosen(path[:-1], own, scope).and_(last, known).subjects
        subjects = table.subjects_only(splits)
        if of == ACROSS:
            return self._chosen(path, table.row_total(splits)).subjects
        names = [one.name for one in path]
        if of in names:
            above = path[: names.index(of) + 1]
            if table.is_subject(of):  # those without a record too
                return self._everybody(splits, above)
            return self._chosen(above, subjects, filtered=False).subjects
        if table.is_subject(of):
            who = table.who(table.subjects_only(self._up_to(of, splits)))
            return np.unique(self.records.people.subject[who])
        return self.body.chosen(self._visit(of, splits), None).subjects

    def _visit(self, of: str, splits: Pairs) -> Pairs:
        """The page, section and column of ``percent_of="AVISIT"``.

        A visit stays inside its test, and does not look at what divides it again. A
        treatment or a sex always stays, because it says whose percentage it is.
        """
        pairs = self._without_ranked(self.scope + splits)
        at = next((i for i, (name, _) in enumerate(pairs) if name == of), -1)
        return tuple(
            p for i, p in enumerate(pairs) if i <= at or self.table.is_subject(p[0])
        )

    def _up_to(self, of: str, splits: Pairs) -> Pairs:
        """The page, section and column of ``percent_of="SEX"``, and what is outside.

        A section of the women stays inside its treatment.
        """
        outside, inside = ([name for name, _ in p] for p in (self.scope, splits))
        if of in inside:
            return self.scope + splits[: inside.index(of) + 1]
        if of not in outside:  # the rows of all subjects above the subgroups
            return self.scope + splits
        scope = self.scope[: outside.index(of) + 1]
        return scope if of in self.records.people.by else scope + splits

    def _line(
        self, label: str, path: tuple[Condition, ...], before: Sequence[Condition] = ()
    ) -> Line:
        """One row. ``before``: the values above it and its own, for "cumulative n"."""
        line = Line(label)
        risk = self._risk(path)
        self._note_risk(label, path)
        empty = bool(path) and self.step.percent_of == KNOWN
        empty = empty and not path[-1].rows.hits[:-1].any() and path[-1].rows.hits[-1]
        if any("events" in p.names for p in self.step.stats):
            self._check_events()
        cells = {}
        within = self._within(path)

        def cell(p: Pattern, leaf: Leaf) -> str:
            subjects = self._subjects(path, leaf.splits)
            base = self._base(path, leaf.splits)
            if leaf.whole:
                return "" if empty else str(base)
            cells[leaf] = subjects
            have = _share(len(subjects), base, p)
            rows = self._rows(path, leaf.splits)
            have.values["events"] = len(rows)
            self._more(have, p, rows, path, leaf)
            if p.has(CUMULATIVE):
                self._add_cumulative(have, path[:-1], before, leaf.splits, base)
            if empty and "n" not in p.names:
                return ""
            if empty:
                p = JUST_N
            elif risk is not None:
                p = _with_whole(p)
            if base == 0 and "N" in p.names and "percent" in p.names:
                have.values["percent"] = "-"
            self._note_interval(p)
            said = {label, *map(self.records.label, self.step.variables)}
            self.body.board.look = self.body.look_of(
                self.step, said, self.scope, p,
                tuple((one.name, one.label) for one in path),
            )  # fmt: skip
            return self.body.board.write(
                p, have, kind=self.kind,
                column=path[-1].name if path else None, level=label,
                within=within, group=leaf.key,
            )  # fmt: skip

        out = self.body.with_statistics(
            line, self.step.stats, cell, lambda _: "",
            lambda leaf: self._behind(path, leaf, before),
            lambda stats: self._source(label, path, stats),
        )  # fmt: skip
        self._check_columns(cells)
        self.table.note(self.records.picked)
        self._note_base()
        return out

    def _within(self, path: Sequence[Condition]) -> str:
        """The section and the rows above, for ``.numbers``."""
        outer = [f"{one.name} = {one.label}" for one in path[:-1]]
        return ", ".join([*filter(None, [self.body.section]), *outer])

    def _more(
        self, have: Have, p: Pattern, rows: Any, path: Sequence[Condition], leaf: Leaf
    ) -> None:  # fmt: skip
        """More numbers for a cell, from a step that builds on this one."""

    def _add_cumulative(
        self, have: Have, above: tuple[Condition, ...], rows: Sequence[Condition],
        splits: Pairs, base: int,
    ) -> None:  # fmt: skip
        """The subjects of this row and all rows above it, each counted once."""
        found = [self._chosen((*above, one), splits).subjects for one in rows]
        count = len(np.unique(np.concatenate(found)))
        have.values["cumulative n"] = count
        have.values["cumulative percent"] = 100 * count / base if base else None
        have.parts = {"cumulative percent": (count, base)}

    def _rows(self, path: Sequence[Condition], splits: Pairs) -> Any:
        """The records of a cell, only those of subjects at risk."""
        rows, risk = self._chosen(path, splits).rows, self._risk(path)
        return rows if risk is None else rows[risk[self.records.subject[rows]]]

    def _note_risk(self, label: str, path: Sequence[Condition]) -> None:
        if self._risk(path[-1:]) is None:  # the row above says it for those below
            return
        said = ", ".join(in_words(self.step.at_risk[label], self.records))
        what = "is the" if self.step.percent_of == WHOLE else "holds only"
        self.table.note(f"{label}: 100 % {what} subjects at risk ({said}).")
        self._note_not_at_risk(label, path)

    def _note_not_at_risk(self, label: str, path: Sequence[Condition]) -> None:
        """Name them also if the row does not print, because nobody else has it."""
        risk = self._risk(path[-1:])
        if risk is None:
            return
        lost = int((~risk[self._chosen(path).subjects]).sum())
        if lost:
            self.table.note(
                f"{label}: {many(lost, 'subject')} with it {_is(lost)} not at risk and "
                f"{_is(lost)} not counted."
            )

    def _risk(self, path: Sequence[Condition]) -> Mask | None:
        """The subjects who can have the event of this row at all.

        Who cannot have an event of a class cannot have one of its terms either.
        """
        limits = self._limits(path)
        if not limits:
            return None
        key = ("risk", id(self.step), tuple(limits))
        if key not in self.body.kept:
            own = [self._can_have(rules) for rules in limits.values()]
            self.body.kept[key] = np.logical_and.reduce(own)
        found: Mask = self.body.kept[key]
        return found

    def _limits(self, path: Sequence[Condition]) -> dict[str, Mapping[str, Any]]:
        """What ``at_risk=`` says about this row and the rows above it."""
        labels = [one.label for one in path] or [str(self.step.label)]
        said = self.step.at_risk
        return {label: said[label] for label in labels if label in said}

    def _can_have(self, rules: Mapping[str, Any]) -> Mask:
        table, people = self.records.table, self.records.people
        for name in rules:
            if not self.records.of_subject(name):
                raise InputError(
                    f"at_risk=: {name} is no column of the subject data, so nobody "
                    "knows who is at risk without an event."
                )
        out = np.zeros(people.count, bool)
        out[people.subject[table.where(rules, "at_risk=")]] = True
        return out

    def _behind(
        self, path: tuple[Condition, ...], leaf: Leaf, before: Sequence[Condition]
    ) -> Behind:
        """For ``.explain()``."""
        found, count = self._rows(path, leaf.splits), self._n(path, leaf.splits)
        values = [(one.name, one.label) for one in path]
        where = self.body.where_in_words(
            self.scope + leaf.splits, self.step.where, *values
        )
        rows = "" if self.records.own else f" with {many(len(found), 'record')}"
        text = f"Counts {many(count, 'subject')}{rows}"
        lines = [f"{text}: {where}." if where else f"{text}."]
        for name, rank in self.records.ranks.items():
            if rank is not None:
                name = self.records.label(name)
                lines.append(f"Each subject has one value of {name}, see per_subject=.")
        lines += self._whole_in_words(path, leaf)
        lines += self._unknown(path, leaf)
        if len(before) > 1 and any(p.has(CUMULATIVE) for p in self.step.stats):
            lines.append(f"Cumulative: this row and {len(before) - 1} above it.")
        return Behind(tuple(lines), self.records, found)

    def _unknown(self, path: tuple[Condition, ...], leaf: Leaf) -> Iterator[str]:
        """Who is in the 100 %, but has no value for the condition of the row."""
        who, records = self._everybody(leaf.splits, path), self.records
        for name in (self.step.where or ()) if records.own else ():
            empty = records.people.subject[records.table.codes(name)[0] < 0]
            if (count := len(np.intersect1d(who, empty))) and count < len(who):
                yield (
                    f"{many(count, 'subject')} of the 100 % without a value of "
                    f"{records.label(name)}."
                )

    def _whole_in_words(self, path: tuple[Condition, ...], leaf: Leaf) -> list[str]:
        """What the count is divided by."""
        base = many(self._base(path, leaf.splits), "subject")
        risks = [
            f"{label} ({'; '.join(in_words(rules, self.records))})"
            for label, rules in self._limits(path).items()
        ]
        only = f", only those at risk of {' and '.join(risks)}" if risks else ""
        return [f"100 % is {base}: {self._base_in_words()}{only}."]

    # ---- for a comparison

    def _source(
        self, label: str, path: tuple[Condition, ...], stats: Sequence[Pattern]
    ) -> Source | None:
        """Who has this row, and who is 100 %, in each group."""
        if not any(p.has(("n", "percent")) for p in stats):
            return None  # events are no subjects
        if path and path[-1].kind == EMPTY:
            return None

        def counted(side: Side) -> tuple[Codes, Any, None]:
            who = self._whole(path, side.splits)
            if self.step.percent_of == ACROSS and side.names[0] not in dict(
                self.table.row_total(side.splits)
            ).values():
                who = self._everybody(side.splits)  # 100 % holds all treatments there
            return who, np.isin(who, self._subjects(path, side.splits)), None

        def of(side: Side) -> tuple[int, int]:
            who, hit, _ = counted(side)
            return int(hit.sum()), len(who)

        return Source(
            "share", of, path[-1].name if path else None, label, self._within(path),
            names=tuple(name for p in stats for name in p.names),
            units=lambda sides: units_from(self.body, sides, counted, self._records_of),
            label=self.records.label(path[-1].name) if path else label,
        )  # fmt: skip

    def _source_of_levels(self) -> Source:
        """The number of subjects with each value of the first column."""
        name = self.step.variables[0]
        every = [*self._conditions(name, ())]
        levels = [one for one in every if one.kind == SINGLE]
        wide = [one for one in every if one.kind == JOINED]

        def counted(side: Side) -> tuple[Codes, Any, None]:
            found = [self._subjects((one,), side.splits) for one in levels]
            place = np.repeat(np.arange(len(found)), [len(own) for own in found])
            return np.concatenate([np.zeros(0, int), *found]), place, None

        def of(side: Side) -> list[int]:
            return [self._n((one,), side.splits) for one in levels]

        def outside(side: Side) -> tuple[int, str]:
            known = counted(side)[0]
            for one in wide:
                own = self._subjects((one,), side.splits)
                if left := len(np.setdiff1d(own, known)):
                    return left, one.label
            return 0, ""

        return Source(
            "table", of, name, None, self.body.section,
            units=lambda sides: units_from(self.body, sides, counted, self._records_of),
            levels=tuple(one.rows.mask for one in levels), outside=outside,
            label=self.records.label(name),
        )  # fmt: skip

    def _records_of(self, side: Side) -> Any:
        """All records of a group here, also those that are not counted."""
        return self.body.chosen(self.scope + side.splits, None).rows

    # ---- checks and notes

    def _check_events(self) -> None:
        for name, rank in self.records.ranks.items():
            if rank is not None:
                raise InputError(
                    f'stats=: "events" counts all records, but per_subject= keeps one '
                    f"value of {name} for each subject. Put the events into a part or "
                    "a table without per_subject=."
                )

    def _check_columns(self, cells: Mapping[Leaf, Any]) -> None:
        """A subject in the columns of grade 1 and grade 3 would count twice."""
        for name in self.table.asked.columns:
            if name in (*WORDS, *self.records.ranks) or self.table.is_subject(name):
                continue
            beside: dict[Any, list[Any]] = {}
            for leaf, subjects in cells.items():
                if self.table.cut(self.records, *_pair(leaf, name)).kind == SINGLE:
                    rest = tuple(p for p in leaf.splits if p[0] != name)
                    beside.setdefault((rest, leaf.statistic), []).append(subjects)
            for own in beside.values():
                together = np.concatenate(own)
                if len(np.unique(together)) < len(together):
                    self._stop_twice(name, "columns", together)

    def _check_once(
        self, name: str, above: tuple[Condition, ...], shown: Sequence[Condition]
    ) -> None:
        if name in self.records.ranks or self.records.of_subject(name):
            return
        single = [one for one in shown if one.kind == SINGLE]
        for pairs in self._all_groups:
            found = [self._chosen((*above, one), pairs).subjects for one in single]
            together = np.concatenate(found) if found else np.zeros(0, int)
            if len(np.unique(together)) == len(together):
                continue
            if self.records.has_order(name):
                self._stop_twice(name, "rows", together)
            if any(p.has(("n", "percent")) for p in self.step.stats):
                self.table.note(
                    "Each subject is counted once in each row and can be in more than "
                    "one row."
                )
            return

    def _stop_twice(self, name: str, where: str, subjects: Any) -> None:
        ids, often = np.unique(subjects, return_counts=True)
        people, records = self.records.people, self.records
        count = int((often > 1).sum())
        who = int(ids[often.argmax()])
        shown = (
            f"subject {people.table.codes(people.id)[1][who]!r}" if people.id else ""
        )
        raise InputError(
            f"{name}: {many(count, 'subject')} would stand in several {where}, for "
            f"example {shown}. For a grade, count each subject once: per_subject="
            f"{{{name!r}: {_order_of(records, name)}. For a visit, where a "
            f"subject belongs in several {where}, write per_subject="
            f'{{{name!r}: "each"}}.'
        )

    def _note_base(self) -> None:
        of = self.step.percent_of
        if of == WHOLE or not self.step.has_percent:
            return
        self.table.note(f"{SHARES}100 % is {self._base_in_words()}.")

    def _base_in_words(self) -> str:
        of = self.step.percent_of
        if of == WHOLE:
            return "all subjects of this column and page"
        if of == RECORD:
            return "the subjects with a record"
        if of == KNOWN:
            rules = "; ".join(in_words(self.step.where, self.records))
            return f"the subjects with a value{f' ({rules})' if rules else ''}"
        if of == ACROSS:
            return f"the total of the row {self._total_in_words()}"
        names = self._names_of_base(of)
        said = " and ".join(map(self.records.label, names))
        if all(map(self.table.is_subject, names)):
            return f"the subjects with the same {said}"
        return f"the subjects with a record of the same {said}"

    def _total_in_words(self) -> str:
        """Do the percentages of a row add up in each treatment, or over all?"""
        table, splits = self.table, self.body.leaves[0].splits
        within = [table.first.label(name) for name, _ in table.row_total(splits)]
        if within:
            return f"within each {' and '.join(within)}"
        over = [self.records.label(name) for name, _ in splits]
        return f"over all values of {' and '.join(over)}" if over else "of the table"

    def _names_of_base(self, of: str) -> list[str]:
        """The sections too: a visit stays in its test, and women in a treatment."""
        if of in self.step.variables:
            return [of]
        inside, splits = self.scope[len(self.body.page) :], self.body.leaves[0].splits
        if self.table.is_subject(of):
            inside, kept = self.table.subjects_only(inside), self._up_to(of, splits)
        else:
            kept = self._visit(of, splits)
        return [*(p[0] for p in inside if p[0] != of and p in kept), of]

    def _note_interval(self, p: Pattern) -> None:
        if any(slot.name.startswith("percent ci") for slot in p.slots):
            from .stat.shares import SHARE_INTERVALS

            method = SHARE_INTERVALS[p.method or "wilson"][0]
            self.table.note(f"{ci(level_of(p))} for percentages: {method}.")


def _is(count: int) -> str:
    return "is" if count == 1 else "are"


def _pair(leaf: Leaf, name: str) -> tuple[str, str]:
    return next(p for p in leaf.splits if p[0] == name)


def _name(pairs: Pairs) -> str:
    return " | ".join(label for _, label in pairs) or EVERYBODY


def _order_of(records: Records, name: str) -> str:
    """What to write for a grade: ``"highest"``, or for a text its values.

    The user must write the order: from A to Z, "High" stands below "Low".
    """
    values = records.codes(name)[1]
    if records.knows_order(name):
        return '"highest"}'
    shown = sorted(map(text_of, values), key=natural)
    return (
        "[...]}, with all values in your order, the lowest first. From A to Z they are "
        + ", ".join(map(repr, shown[:8]))
    )


def _with_whole(p: Pattern) -> Pattern:
    """``n (%)`` as ``n/N (%)``. A cell that names N already stays as it is."""
    if "N" in p.names or "n" not in p.names or "percent" not in p.names:
        return p
    parts: list[Any] = []
    for one in p.parts:
        parts.append(one)
        if one == Slot("n"):
            parts += ["/", Slot("N")]
    return replace(p, parts=tuple(parts))


def _share(count: int, out_of: int, p: Pattern) -> Have:
    """n, N and percent, and its interval if the cell shows it."""
    values: dict[str, Any] = {
        "n": count, "N": out_of, "percent": 100 * count / out_of if out_of else None
    }  # fmt: skip
    methods = {}
    if out_of and any(slot.name.startswith("percent ci") for slot in p.slots):
        from .stat.shares import SHARE_INTERVALS, proportion

        method = p.method or "wilson"
        found = proportion(count, out_of, method, level_of(p))
        assert found.conf_low is not None and found.conf_high is not None
        values["percent ci"] = (100 * found.conf_low, 100 * found.conf_high)
        methods = {"percent ci": SHARE_INTERVALS[method][0]}
    return Have(values, count, out_of, methods=methods, confidence=level_of(p))
