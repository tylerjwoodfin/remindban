"""Reminders and cards, with no knowledge of a particular kanban vendor."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from enum import Enum

from dateutil.relativedelta import relativedelta


class RepeatMode(Enum):
    """How a finished card schedules its next due date.

    These names match the Vikunja user docs. ``to_vikunja`` maps them onto the
    v2.6 fields ``repeat_after`` (seconds) and ``repeat_mode`` (0, 1, or 2).
    """

    NONE = "none"
    INTERVAL = "interval"
    MONTHLY = "monthly"
    FROM_CURRENT_DATE = "from_current_date"


_UNIT_SECONDS = {
    "days": 86_400,
    "weeks": 7 * 86_400,
}
_UNITS = {"days", "weeks", "months", "years"}


@dataclass(frozen=True)
class RepeatSpec:
    """A recurrence RemindBan can store on a card."""

    mode: RepeatMode = RepeatMode.NONE
    every: int = 1
    unit: str = "days"

    def __post_init__(self) -> None:
        if self.every < 1:
            raise ValueError("Repeat interval must be at least 1.")
        if self.unit not in _UNITS:
            raise ValueError(f"Unknown repeat unit {self.unit!r}.")
        if self.mode is RepeatMode.MONTHLY and (self.every != 1 or self.unit != "days"):
            raise ValueError("Monthly repeat uses the due date's day of the month.")

    @classmethod
    def none(cls) -> RepeatSpec:
        return cls()

    @classmethod
    def interval(cls, every: int, unit: str) -> RepeatSpec:
        return cls(RepeatMode.INTERVAL, every, unit)

    @classmethod
    def monthly(cls) -> RepeatSpec:
        return cls(RepeatMode.MONTHLY, 1, "days")

    @classmethod
    def from_current_date(cls, every: int, unit: str) -> RepeatSpec:
        return cls(RepeatMode.FROM_CURRENT_DATE, every, unit)

    @property
    def remindban_managed(self) -> bool:
        """True when Vikunja 2.6 cannot keep this repeat on a calendar.

        Days and weeks map to ``repeat_after``. One month maps to monthly mode.
        Several months, and any number of calendar years, are advanced by
        ``remindban sync`` after the card is completed.
        """

        if self.mode is RepeatMode.NONE or self.mode is RepeatMode.MONTHLY:
            return False
        return self.unit in {"months", "years"}

    def to_vikunja(self) -> tuple[int, int]:
        """Return ``(repeat_after, repeat_mode)`` for Vikunja 2.6.

        A RemindBan-managed repeat is stored as no Vikunja repeat. The schedule
        lives beside the notes and ``remindban sync`` applies it.
        """

        if self.mode is RepeatMode.NONE or self.remindban_managed:
            return 0, 0
        if self.mode is RepeatMode.MONTHLY:
            return 0, 1
        seconds = _UNIT_SECONDS[self.unit] * self.every
        mode = 2 if self.mode is RepeatMode.FROM_CURRENT_DATE else 0
        return seconds, mode

    def describe(self) -> str:
        if self.mode is RepeatMode.NONE:
            return "Does not repeat"
        if self.mode is RepeatMode.MONTHLY:
            return "Monthly, on this day of the month"
        count = f"{self.every} " if self.every != 1 else ""
        unit = self.unit if self.every != 1 else self.unit[:-1]
        if self.unit == "years":
            base = f"Every {count}{unit}, on this calendar day"
        elif self.unit == "months":
            base = f"Every {count}{unit}"
        else:
            base = f"Every {count}{unit}"
        if self.mode is RepeatMode.FROM_CURRENT_DATE:
            return f"{base} after you complete it"
        return base

    def advance(self, due: date, *, completed_on: date) -> date:
        """Next calendar date after this RemindBan-managed repeat is completed."""

        anchor = completed_on if self.mode is RepeatMode.FROM_CURRENT_DATE else due
        if self.unit == "months":
            return anchor + relativedelta(months=self.every)
        if self.unit == "years":
            return anchor + relativedelta(years=self.every)
        raise ValueError(f"Vikunja already repeats every {self.every} {self.unit}.")


@dataclass(frozen=True)
class ReminderDraft:
    """A reminder ready to become a backlog card.

    ``due`` is missing for a RemindMail ``later`` reminder. ``email``,
    ``command``, and ``delete_after`` are kept when the board has no matching
    field of its own.
    """

    title: str
    due: date | None
    repeat: RepeatSpec = field(default_factory=RepeatSpec.none)
    notes: str = ""
    labels: tuple[str, ...] = ()
    email: str | None = None
    command: str | None = None
    delete_after: bool = False

    @property
    def date_label(self) -> str | None:
        return self.due.isoformat() if self.due else None


@dataclass(frozen=True)
class Card:
    """A task as RemindBan sees it after reading the board."""

    id: str
    identifier: str
    title: str
    notes: str
    due: date | None
    labels: tuple[str, ...]
    bucket: str
    done: bool
    repeat_after: int = 0
    repeat_mode: int = 0
    url: str = ""
    email: str | None = None
    command: str | None = None
    delete_after: bool = False
    managed_repeat: RepeatSpec | None = None


@dataclass(frozen=True)
class BackendCapabilities:
    """What the connected kanban tool can do without RemindBan's help."""

    derived_buckets: bool
    reason: str
