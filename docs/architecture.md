# Architecture

RemindBan is a terminal client. It does not keep its own reminder database. The kanban board is the store.

```
form or flags
    -> ReminderDraft
    -> KanbanBackend.create_reminder
    -> backlog card, due date at 11:59pm

remindban sync
    -> plan from due dates
    -> move between Backlog and Today
```

## Kanban backends

`KanbanBackend` is the whole vendor surface: make sure the project and buckets exist, create a card, list cards, move a card, and update labels. `open_backend` picks the class from `kanban.provider`. v1 has one branch, `vikunja`.

Each backend reports whether it can show a derived bucket itself. Vikunja's answer is no. Its filter buckets are a fixed set of filters, and enabling them replaces manual columns, so they cannot keep Backlog, In Progress, and Done while filling Today from "due on or before today." `remindban sync` is the fallback. A later backend that can derive the column should say so; sync and `install-sync` then leave the board alone.

## Buckets

A `BucketCatalog` is an ordered list of `BucketSpec` values. Each spec has a stable key, a title written to the board, and a role:

| Role | v1 title | Sync |
| --- | --- | --- |
| intake | Backlog | New cards land here. Future-dated cards in Today are sent back here. |
| derived | Today | Cards whose due date is today or earlier, unless they are sticky. |
| active | In Progress | Never moved by sync. |
| done | Done | Not moved for an ordinary date change, and not deleted. A finished RemindBan-managed repeat is moved out of Done and reopened on its next date. Vikunja's done bucket marks a card done. |

v1 does not read custom buckets from the config file. `parse_bucket_specs` is the loader a later release can call. Sync already takes a catalog, so it does not assume the four titles except through that catalog.

## Dates

The composer parses a phrase into a due date and a `RepeatSpec`. Saving writes:

- `due_date` at 11:59pm in the local timezone
- Vikunja `repeat_after` and `repeat_mode` when the reminder repeats in days, weeks, or one month
- a `<!-- remindban -->` block at the end of the description when the card has an email, a shell command, `delete_after`, or a multi-month or yearly repeat. The notes stay above that block. RemindBan does not run the command.

A card with a due date does not get a bare `YYYY-MM-DD` label. Sync removes one if it is already there, and leaves every other label in place. A card with no due date can still match Today when a label contains an ISO date on or before today.

## Scheduling

`sync.time` is a local `HH:MM`, default `03:00`. `remindban install-sync` writes a crontab line. `--systemd` writes a user timer instead. The job runs `remindban sync`. `sync.enabled: false` refuses the installer; the command itself still runs when you call it.

## Errors

Expected failures are `RemindBanError` subclasses (`ConfigError`, `ParseError`, `KanbanError`, `ScheduleError`). The CLI prints `remindban: ...` and exits `1`. HTTP 401 and 403 name the route and do not echo the token. Vikunja uses that status both for a bad token and for a scoped token that is missing the route. Unexpected exceptions are one line unless `--debug` is set.
