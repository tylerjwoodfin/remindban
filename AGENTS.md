# RemindBan

RemindBan files reminders as cards on a kanban board. Vikunja is the only provider in v1. When it is configured, cards are written to the project titled **Remindban**.

## Branching

This repo uses `main`. Cut ticket branches from `main` and name them `tjw-###` (lowercase). Open pull requests back into `main`.

Commit messages start with the ticket ref, for example `TJW-416: short summary`.

## Where things live

- `src/remindban/kanban.py` is the backend interface. A new kanban tool is a new class plus a branch in `open_backend`. Vikunja is `vikunja.py` and speaks API v2.
- `src/remindban/buckets.py` is the bucket catalog. v1 always uses Backlog, Today, In Progress, and Done. `buckets.configurable: true` is rejected on purpose.
- Today is **derived** from the due date: today or earlier. Vikunja cannot keep manual columns and also compute that column, so `remindban sync` moves cards. Do not pull cards out of In Progress or Done.
- New cards go to Backlog. The due date is 11:59pm local time on the reminder date. Do not add a `YYYY-MM-DD` label when a due date is set. A RemindMail `later` reminder has no due date.
- Repeat rules map onto Vikunja 2.6 `repeat_after` (seconds) and `repeat_mode` (`0` interval, `1` monthly, `2` from the current date). Several months, and calendar years, are stored in the description and advanced by `remindban sync`. See [docs/repeating-tasks.md](docs/repeating-tasks.md).
- `src/remindban/migrate.py` copies a RemindMail YAML file. `remindban migrate` is the command. See [docs/migration.md](docs/migration.md).

## Checks

```bash
python3 -m pytest
```

## Vikunja

Use the loopback API (`vikunja.api_root`, normally `http://127.0.0.1:3456/api/v1`). RemindBan rewrites that to `/api/v2`. Do not call `https://v.tyler.cloud/api/v1`; Authentik sits in front of that host.

Do not print `vikunja.api_token` or any other secret.

## Scope

Ask before fixing unrelated bugs.
