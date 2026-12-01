"""Fields Vikunja does not have a column for.

Email, a shell command, delete-after-complete, and calendar repeats live in a
``remindban`` block at the end of the description. The notes above that block
stay the description a person reads.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import yaml

from remindban.models import RepeatMode, RepeatSpec

_BLOCK = re.compile(r"\n*<!-- remindban\n(.*?)-->\s*\Z", re.DOTALL)


@dataclass(frozen=True)
class CardDetails:
    notes: str = ""
    email: str | None = None
    command: str | None = None
    delete_after: bool = False
    managed_repeat: RepeatSpec | None = None


def render_description(draft_notes: str, details: CardDetails) -> str:
    payload: dict[str, object] = {}
    if details.email:
        payload["email"] = details.email
    if details.command:
        payload["command"] = details.command
    if details.delete_after:
        payload["delete_after"] = True
    repeat = details.managed_repeat
    if repeat and repeat.remindban_managed:
        payload["repeat_every"] = repeat.every
        payload["repeat_unit"] = repeat.unit
        payload["repeat_mode"] = repeat.mode.value
    notes = draft_notes.strip()
    if not payload:
        return notes
    dumped = yaml.safe_dump(payload, sort_keys=True).strip()
    block = f"<!-- remindban\n{dumped}\n-->"
    return f"{notes}\n\n{block}" if notes else block


def parse_description(text: str | None) -> CardDetails:
    raw = text or ""
    match = _BLOCK.search(raw)
    if not match:
        return CardDetails(notes=raw.strip())
    notes = raw[: match.start()].strip()
    try:
        loaded = yaml.safe_load(match.group(1)) or {}
    except yaml.YAMLError:
        return CardDetails(notes=raw.strip())
    if not isinstance(loaded, dict):
        return CardDetails(notes=raw.strip())
    repeat = _repeat(loaded)
    email = str(loaded["email"]).strip() if loaded.get("email") else None
    command = str(loaded["command"]) if loaded.get("command") else None
    return CardDetails(
        notes=notes,
        email=email or None,
        command=command or None,
        delete_after=bool(loaded.get("delete_after")),
        managed_repeat=repeat,
    )


def _repeat(loaded: dict) -> RepeatSpec | None:
    if "repeat_every" not in loaded and "repeat_unit" not in loaded:
        return None
    try:
        mode = RepeatMode(str(loaded.get("repeat_mode") or RepeatMode.INTERVAL.value))
        every = int(loaded.get("repeat_every") or 1)
        unit = str(loaded.get("repeat_unit") or "months")
        spec = RepeatSpec(mode, every, unit)
    except (TypeError, ValueError):
        return None
    return spec if spec.remindban_managed else None
