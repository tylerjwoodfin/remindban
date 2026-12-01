"""Copy a RemindMail YAML file onto the kanban board.

The schedule math matches RemindMail: weekday and interval phases use the
1970-01-01 epoch and ``offset``. A comma-separated ``day`` becomes one card
per weekday, which is what RemindMail already does when it reads the file.
"""

from __future__ import annotations

import calendar
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

import yaml

from remindban.errors import ParseError
from remindban.models import Card, ReminderDraft, RepeatMode, RepeatSpec

_EXACT_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

_WEEKDAYS = {
    "sun": 6,
    "mon": 0,
    "tue": 1,
    "wed": 2,
    "thu": 3,
    "fri": 4,
    "sat": 5,
}
_KNOWN = {
    "name",
    "every",
    "unit",
    "offset",
    "day",
    "dom",
    "date",
    "later",
    "delete",
    "notes",
    "command",
    "email",
    "tags",
}


def default_remindmail_path() -> Path | None:
    try:
        from cabinet import Cabinet
    except ImportError:
        return None
    try:
        value = Cabinet().get("remindmail", "path", "file", return_type=str) or ""
    except Exception:
        return None
    text = str(value).strip()
    return Path(text).expanduser() if text else None


def load_reminders(path: Path) -> list[dict[str, Any]]:
    try:
        loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise ParseError(f"Could not read {path}: {exc.strerror or exc}") from exc
    except yaml.YAMLError as exc:
        raise ParseError(f"Could not parse {path}: {exc}") from exc
    if loaded is None:
        return []
    if not isinstance(loaded, dict) or not isinstance(loaded.get("reminders"), list):
        raise ParseError(f"{path} needs a top-level reminders list.")
    return loaded["reminders"]


def draft_key(draft: ReminderDraft) -> tuple:
    """Identity used to skip a card that was already copied."""

    return (
        " ".join(draft.title.casefold().split()),
        draft.due.isoformat() if draft.due else "",
        *_repeat_key(draft.repeat),
        (draft.email or "").casefold(),
        draft.delete_after,
        draft.command or "",
        tuple(sorted(label.casefold() for label in draft.labels)),
    )


def card_key(card: Card) -> tuple:
    return (
        " ".join(card.title.casefold().split()),
        card.due.isoformat() if card.due else "",
        *_card_repeat_key(card),
        (card.email or "").casefold(),
        card.delete_after,
        card.command or "",
        tuple(
            sorted(
                label.casefold()
                for label in card.labels
                if not _EXACT_DATE.fullmatch(label)
            )
        ),
    )


def schedule_phrase(draft: ReminderDraft) -> str:
    when = "no date" if draft.due is None else draft.due.isoformat()
    parts = [when]
    if draft.repeat.mode is not RepeatMode.NONE:
        parts.append(draft.repeat.describe())
    return " · ".join(parts)


def migrate_file(path: Path, *, today: date | None = None) -> list[ReminderDraft]:
    anchor = today or date.today()
    drafts: list[ReminderDraft] = []
    for index, entry in enumerate(load_reminders(path), start=1):
        if not isinstance(entry, dict):
            raise ParseError(f"Reminder {index} is not a mapping.")
        drafts.extend(migrate_entry(entry, today=anchor, index=index))
    return drafts


def migrate_entry(entry: dict[str, Any], *, today: date, index: int = 1) -> list[ReminderDraft]:
    unknown = sorted(set(entry) - _KNOWN)
    if unknown:
        names = ", ".join(unknown)
        raise ParseError(
            f"Reminder {index} has unsupported fields: {names}. "
            "Add them to the RemindMail migration before copying this file."
        )
    title = " ".join(str(entry.get("name") or "").split())
    if not title:
        raise ParseError(f"Reminder {index} needs a name.")
    shared = _shared(entry)
    if entry.get("later"):
        return [ReminderDraft(title=title, due=None, **shared)]
    if "date" in entry:
        due, repeat = _from_date(entry["date"], today, index)
        return [ReminderDraft(title=title, due=due, repeat=repeat, **shared)]
    if "dom" in entry:
        day = int(entry["dom"])
        if day < 1 or day > 31:
            raise ParseError(f"Reminder {index} has a day of month outside 1-31.")
        return [
            ReminderDraft(
                title=title,
                due=_next(today, lambda candidate: candidate.day == day, 366),
                repeat=RepeatSpec.monthly(),
                **shared,
            )
        ]
    if "day" in entry:
        names = [part.strip().casefold() for part in str(entry["day"]).split(",") if part.strip()]
        if not names:
            raise ParseError(f"Reminder {index} has an empty day.")
        every = int(entry.get("every") or 1)
        offset = int(entry.get("offset") or 0)
        drafts = []
        for name in names:
            if name not in _WEEKDAYS:
                raise ParseError(f"Reminder {index} has an unknown day {name!r}.")
            weekday = _WEEKDAYS[name]
            due = _next(
                today,
                lambda candidate, weekday=weekday, every=every, offset=offset: (
                    candidate.weekday() == weekday and _week_phase(candidate, every, offset)
                ),
                every * 7 + 7,
            )
            repeat = RepeatSpec.interval(every, "weeks") if every else RepeatSpec.interval(1, "weeks")
            drafts.append(ReminderDraft(title=title, due=due, repeat=repeat, **shared))
        return drafts
    if "every" in entry:
        unit = str(entry.get("unit") or "days")
        every = int(entry["every"])
        offset = int(entry.get("offset") or 0)
        if every < 1:
            raise ParseError(f"Reminder {index} has an every value below 1.")
        due, repeat = _from_every(today, every, unit, offset, index)
        return [ReminderDraft(title=title, due=due, repeat=repeat, **shared)]
    raise ParseError(f"Reminder {index} ({title}) has no schedule. Use later: true to keep it undated.")


def _shared(entry: dict[str, Any]) -> dict[str, Any]:
    tags = entry.get("tags") or []
    if isinstance(tags, str):
        labels = tuple(part.strip() for part in tags.split(",") if part.strip())
    elif isinstance(tags, list):
        labels = tuple(str(tag).strip() for tag in tags if str(tag).strip())
    else:
        labels = ()
    email = str(entry["email"]).strip() if entry.get("email") else None
    command = str(entry["command"]) if entry.get("command") else None
    notes = str(entry.get("notes") or "").strip()
    return {
        "notes": notes,
        "labels": labels,
        "email": email or None,
        "command": command or None,
        "delete_after": bool(entry.get("delete")),
    }


def _from_date(value: Any, today: date, index: int) -> tuple[date, RepeatSpec]:
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value, RepeatSpec.none()
    text = str(value).strip()
    parts = text.split("-")
    if len(parts) == 3:
        year, month, day = (int(part) for part in parts)
        return _real(year, month, day, index), RepeatSpec.none()
    if len(parts) == 2:
        month, day = (int(part) for part in parts)
        due = _next_annual(today, month, day, index)
        return due, RepeatSpec.interval(1, "years")
    raise ParseError(f"Reminder {index} has a date RemindBan cannot read: {text!r}.")


def _from_every(today: date, every: int, unit: str, offset: int, index: int) -> tuple[date, RepeatSpec]:
    if unit == "days":
        due = _next(today, lambda candidate: _day_phase(candidate, every, offset), every + 1)
        return due, RepeatSpec.interval(every, "days")
    if unit == "weeks":
        due = _next(today, lambda candidate: _week_phase(candidate, every, offset), every * 7 + 7)
        return due, RepeatSpec.interval(every, "weeks")
    if unit == "months":
        due = _next(
            today,
            lambda candidate: candidate.day == 1 and _month_phase(candidate, every, offset),
            every * 32 + 32,
        )
        repeat = RepeatSpec.monthly() if every == 1 else RepeatSpec.interval(every, "months")
        return due, repeat
    raise ParseError(f"Reminder {index} has an unknown unit {unit!r}. Use days, weeks, or months.")


def _next(today: date, predicate, horizon: int) -> date:
    for step in range(horizon):
        candidate = today + timedelta(days=step)
        if predicate(candidate):
            return candidate
    raise ParseError("Could not find the next date for a reminder within its repeat window.")


def _day_phase(candidate: date, every: int, offset: int) -> bool:
    if every <= 1:
        return True
    days = (candidate - date(1970, 1, 1)).days - offset
    return days % every == 0


def _week_phase(candidate: date, every: int, offset: int) -> bool:
    if every <= 1:
        return True
    weeks = (candidate - date(1970, 1, 1)).days // 7 - offset
    return weeks % every == 0


def _month_phase(candidate: date, every: int, offset: int) -> bool:
    if every <= 1:
        return True
    epoch = date(1970, 1, 1)
    months = (candidate.year - epoch.year) * 12 + (candidate.month - epoch.month) - offset
    return months % every == 0


def _next_annual(today: date, month: int, day: int, index: int) -> date:
    due = _annual(today.year, month, day, index)
    if due < today:
        due = _annual(today.year + 1, month, day, index)
    return due


def _annual(year: int, month: int, day: int, index: int) -> date:
    # RemindMail fires Feb 29 on Feb 28 in a non-leap year.
    if month == 2 and day == 29 and not calendar.isleap(year):
        day = 28
    return _real(year, month, day, index)


def _repeat_key(repeat: RepeatSpec) -> tuple[str, int, str]:
    if repeat.mode is RepeatMode.NONE:
        return ("none", 0, "")
    return (repeat.mode.value, repeat.every, repeat.unit)


def _card_repeat_key(card: Card) -> tuple[str, int, str]:
    if card.managed_repeat:
        return _repeat_key(card.managed_repeat)
    if card.repeat_mode == 1:
        return ("monthly", 1, "days")
    if card.repeat_after <= 0:
        return ("none", 0, "")
    mode = "from_current_date" if card.repeat_mode == 2 else "interval"
    week = 7 * 86_400
    day = 86_400
    if card.repeat_after % week == 0:
        return (mode, card.repeat_after // week, "weeks")
    if card.repeat_after % day == 0:
        return (mode, card.repeat_after // day, "days")
    return (mode, card.repeat_after, "seconds")


def _real(year: int, month: int, day: int, index: int) -> date:
    try:
        return date(year, month, day)
    except ValueError as exc:
        raise ParseError(f"Reminder {index} has an impossible date.") from exc

