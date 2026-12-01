"""Decide which cards belong in the derived Today bucket.

The kanban tool is not asked to compute this. Callers that can derive the
column themselves should skip applying the plan.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date

from remindban.buckets import BucketCatalog
from remindban.models import Card, RepeatMode

_DATE_IN_TEXT = re.compile(r"\d{4}-\d{2}-\d{2}")
_EXACT_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


@dataclass(frozen=True)
class Relabel:
    card: Card
    labels: tuple[str, ...]


@dataclass(frozen=True)
class Move:
    card: Card
    bucket: str


@dataclass(frozen=True)
class Delete:
    card: Card


@dataclass(frozen=True)
class Reopen:
    """Complete a RemindBan-managed repeat: new due date and a bucket."""

    card: Card
    due: date
    bucket: str


def belongs_in_today(labels: tuple[str, ...] | list[str], today: date) -> bool:
    """True when any label contains an ISO date on or before ``today``."""

    for label in labels:
        for match in _DATE_IN_TEXT.findall(label):
            try:
                found = date.fromisoformat(match)
            except ValueError:
                continue
            if found <= today:
                return True
    return False


def due_for_today(card: Card, today: date) -> bool:
    """True when the due date is today or earlier.

    A card with no due date can still qualify from a label that contains an
    ISO date. A card that already has a due date does not, and it does not
    get a date label of its own.
    """

    if card.due is not None:
        return card.due <= today
    return belongs_in_today(card.labels, today)


def labels_without_due_date(card: Card) -> tuple[str, ...] | None:
    """Drop bare ``YYYY-MM-DD`` labels when the due date already records the day.

    Other labels stay. Returns None when there is nothing to remove.
    """

    if card.done or card.due is None:
        return None
    kept = tuple(label for label in card.labels if not _EXACT_DATE.fullmatch(label))
    if kept == card.labels:
        return None
    return kept


def plan_sync(
    cards: list[Card],
    catalog: BucketCatalog,
    today: date,
) -> list[Relabel | Move | Delete | Reopen]:
    """Plan label repairs, moves, and managed repeats.

    In Progress and Done stay where they are. A finished RemindBan-managed
    repeat is the exception: sync gives it the next calendar date. Marking a
    card done does not delete it.
    """

    actions: list[Relabel | Move | Delete | Reopen] = []
    derived = catalog.derived.title
    intake = catalog.intake.title
    sticky = catalog.sticky_titles()
    for card in cards:
        if card.done and card.managed_repeat and card.due:
            nxt = _next_managed(card, today)
            target = derived if nxt <= today else intake
            actions.append(Reopen(card, nxt, target))
            updated = labels_without_due_date(_replace_due(card, nxt))
            if updated is not None:
                actions.append(Relabel(_replace_due(card, nxt), updated))
            continue
        if card.done:
            continue
        updated = labels_without_due_date(card)
        if updated is not None:
            actions.append(Relabel(card, updated))
        current = card.bucket.casefold()
        if current in sticky:
            continue
        in_today = current == derived.casefold()
        belongs = due_for_today(card, today)
        if belongs and not in_today:
            actions.append(Move(card, derived))
        elif in_today and not belongs:
            actions.append(Move(card, intake))
    return actions


def _replace_due(card: Card, due: date) -> Card:
    from dataclasses import replace

    return replace(card, due=due, done=False)


def _next_managed(card: Card, today: date) -> date:
    repeat = card.managed_repeat
    assert repeat is not None and card.due is not None
    if repeat.mode is RepeatMode.FROM_CURRENT_DATE:
        return repeat.advance(card.due, completed_on=today)
    nxt = card.due
    for _ in range(480):
        nxt = repeat.advance(nxt, completed_on=today)
        if nxt >= today:
            return nxt
    return nxt
