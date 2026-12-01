from datetime import date
from pathlib import Path

import pytest

from remindban.errors import ParseError
from remindban.migrate import card_key, draft_key, migrate_entry, migrate_file
from remindban.models import Card, RepeatMode, RepeatSpec

TODAY = date(2026, 10, 10)


def test_later_has_no_date_and_stays_a_card():
    draft = migrate_entry({"name": "Someday", "later": True}, today=TODAY)[0]
    assert draft.due is None
    assert draft.repeat.mode is RepeatMode.NONE
    assert draft.date_label is None


def test_offsets_use_the_1970_epoch_and_multi_day_splits():
    days = migrate_entry({"name": "Days", "every": 12, "unit": "days", "offset": 6}, today=TODAY)[0]
    assert days.due == date(2026, 10, 16)
    assert days.repeat.to_vikunja() == (12 * 86400, 0)

    months = migrate_entry(
        {"name": "Quarter", "every": 3, "unit": "months", "offset": 2},
        today=TODAY,
    )[0]
    assert months.due == date(2026, 12, 1)
    assert months.repeat.remindban_managed
    assert months.repeat.to_vikunja() == (0, 0)

    split = migrate_entry({"name": "Both", "day": "tue,thu"}, today=TODAY)
    assert [item.due for item in split] == [date(2026, 10, 13), date(2026, 10, 15)]
    assert all(item.repeat.to_vikunja() == (7 * 86400, 0) for item in split)

    phased = migrate_entry(
        {"name": "Wed", "day": "wed", "every": 2, "offset": 1, "email": "person@example.com"},
        today=TODAY,
    )[0]
    assert phased.due == date(2026, 10, 21)
    assert phased.email == "person@example.com"


def test_dates_dom_and_delete_after():
    annual = migrate_entry({"name": "Birthday", "date": "09-20"}, today=TODAY)[0]
    assert annual.due == date(2027, 9, 20)
    assert annual.repeat == RepeatSpec.interval(1, "years")

    leap = migrate_entry({"name": "Leap", "date": "02-29"}, today=date(2026, 3, 1))[0]
    assert leap.due == date(2027, 2, 28)

    once = migrate_entry({"name": "Once", "date": date(2026, 10, 1), "delete": True}, today=TODAY)[0]
    assert once.due == date(2026, 10, 1)
    assert once.delete_after is True
    assert once.repeat.mode is RepeatMode.NONE

    dom = migrate_entry({"name": "Rent", "dom": 7}, today=TODAY)[0]
    assert dom.due == date(2026, 11, 7)
    assert dom.repeat.mode is RepeatMode.MONTHLY

    assert migrate_entry({"name": "Today", "dom": 10}, today=TODAY)[0].due == TODAY


def test_notes_tags_and_command_are_kept_but_not_run():
    draft = migrate_entry(
        {
            "name": "Script",
            "later": True,
            "notes": "see the script",
            "command": "echo hello",
            "tags": ["home", "errand"],
        },
        today=TODAY,
    )[0]
    assert draft.notes == "see the script"
    assert draft.command == "echo hello"
    assert draft.labels == ("home", "errand")


def test_unknown_fields_are_refused(tmp_path: Path):
    path = tmp_path / "remindmail.yml"
    path.write_text("reminders:\n  - name: Mystery\n    later: true\n    color: blue\n", encoding="utf-8")
    with pytest.raises(ParseError, match="color"):
        migrate_file(path, today=TODAY)


def test_copied_card_has_the_same_identity_as_the_draft():
    draft = migrate_entry(
        {"name": "Quarter", "every": 3, "unit": "months", "offset": 3, "delete": True},
        today=TODAY,
    )[0]
    card = Card(
        id="1",
        identifier="REMINDBAN-1",
        title=draft.title,
        notes="",
        due=draft.due,
        labels=(draft.date_label or "", "home"),
        bucket="Backlog",
        done=False,
        delete_after=True,
        managed_repeat=draft.repeat,
    )
    assert draft.due == date(2027, 1, 1)
    assert card_key(card) != draft_key(draft)
    matching = Card(
        id="1",
        identifier="REMINDBAN-1",
        title="Quarter",
        notes="",
        due=date(2027, 1, 1),
        labels=("2027-01-01",),
        bucket="Backlog",
        done=False,
        delete_after=True,
        managed_repeat=RepeatSpec.interval(3, "months"),
    )
    assert card_key(matching) == draft_key(draft)
