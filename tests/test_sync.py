from datetime import date

from remindban.buckets import BucketCatalog
from remindban.models import Card, RepeatSpec
from remindban.sync import Move, Relabel, Reopen, belongs_in_today, plan_sync

TODAY = date(2026, 10, 10)
CATALOG = BucketCatalog.defaults()


def card(**kwargs) -> Card:
    base = dict(
        id="1",
        identifier="REMINDBAN-1",
        title="Pay rent",
        notes="",
        due=None,
        labels=(),
        bucket="Backlog",
        done=False,
    )
    base.update(kwargs)
    return Card(**base)


def test_label_dates_on_or_before_today_qualify():
    assert belongs_in_today(("2026-10-10",), TODAY)
    assert belongs_in_today(("before:2026-10-01",), TODAY)
    assert not belongs_in_today(("2026-10-11",), TODAY)
    assert not belongs_in_today(("2026-02-31", "home"), TODAY)
    assert not belongs_in_today(("home",), TODAY)


def test_backlog_card_due_today_is_moved_without_a_date_label():
    actions = plan_sync([card(due=TODAY, labels=("home",))], CATALOG, TODAY)
    assert actions == [Move(card(due=TODAY, labels=("home",)), "Today")]


def test_future_card_in_today_drops_its_date_label_and_returns_to_backlog():
    source = card(id="4", due=date(2026, 10, 20), labels=("2026-10-01", "home"), bucket="Today")
    actions = plan_sync([source], CATALOG, TODAY)
    assert actions == [
        Relabel(source, ("home",)),
        Move(source, "Backlog"),
    ]


def test_in_progress_and_done_are_not_moved():
    active = card(id="2", due=TODAY, bucket="In Progress", labels=("home",))
    finished = card(id="3", due=TODAY, bucket="Backlog", done=True, labels=("2026-10-10",))
    assert plan_sync([active, finished], CATALOG, TODAY) == []


def test_finished_cards_stay_and_managed_repeats_reopen():
    finished = card(id="5", title="Once", due=date(2026, 10, 1), done=True, delete_after=True)
    yearly = card(
        id="6",
        title="Annual",
        due=date(2026, 9, 20),
        done=True,
        bucket="Done",
        managed_repeat=RepeatSpec.interval(1, "years"),
    )
    actions = plan_sync([finished, yearly], CATALOG, TODAY)
    assert actions == [Reopen(yearly, date(2027, 9, 20), "Backlog")]


def test_undated_backlog_card_is_not_pulled_into_today():
    later = card(id="7", title="Someday", due=None, labels=(), bucket="Backlog")
    assert plan_sync([later], CATALOG, TODAY) == []


def test_already_correct_today_card_loses_only_its_date_label():
    source = card(due=TODAY, labels=("2026-10-10", "home"), bucket="Today")
    assert plan_sync([source], CATALOG, TODAY) == [Relabel(source, ("home",))]
