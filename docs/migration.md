# RemindMail migration

`remindban migrate` copies a RemindMail YAML file onto the Remindban project. Each reminder becomes one or more Backlog cards.

```bash
remindban migrate --dry-run
remindban migrate
remindban migrate ~/syncthing/notes/remindmail.yml
remindban migrate ~/syncthing/notes/remindmail.yml --force
```

With no path, the file is Cabinet `remindmail.path.file`. `--file` is still the RemindBan config, not the YAML file. `--dry-run` lists what would be created and still reads the board so existing cards are skipped. A later run skips a card with the same title, due date, repeat, email, command, delete-after flag, and non-date labels. `--force` copies those again.

The YAML file is not modified.

## Fields

| RemindMail | RemindBan |
| --- | --- |
| `name` | Card title. |
| `later: true` | Backlog card with no due date. It is not pulled into Today. |
| `date: YYYY-MM-DD` | That due date, including a date that has already passed. No repeat. Sync moves a past date into Today. |
| `date: MM-DD` | Next occurrence of that month and day, repeating every calendar year. Feb 29 uses Feb 28 in a non-leap year, matching RemindMail. |
| `dom` | That day of every month (`repeat_mode` 1). The first due date is the next such day, including today. |
| `day` | That weekday, every week. `every` and `offset` apply. `tue,thu` becomes one card per weekday. |
| `every` + `unit: days` or `weeks` | Vikunja interval. `offset` chooses the first due date on or after today whose distance from 1970-01-01 matches RemindMail, and the interval keeps that phase. |
| `every: 1` + `unit: months` | Monthly mode, due on the 1st. |
| `every` greater than 1 + `unit: months` | RemindBan advances the calendar after the card is done. Vikunja's own repeat stays off. The first due date is the next 1st in that phase. |
| `delete: true` | Recorded on the card. Marking it Done does not remove it. |
| `notes` | Description, above the RemindBan block. |
| `tags` | Labels. A dated card does not also get a `YYYY-MM-DD` label. |
| `email` | Kept in the description block and shown on `remindban list`. Nothing is mailed. |
| `command` | Kept in the description block. RemindBan does not run it. |

`later` wins over a date. Then date, day of month, weekday, and `every`, which is the order RemindMail reads the file.

An unknown key is an error. The copy stops before writing, so a new RemindMail field is not dropped quietly.

## What sync does with these cards

Day, week, and single-month repeats stay Vikunja repeats. Due dates are 11:59pm local time. After Vikunja creates the next occurrence, sync moves the card between Backlog and Today from that due date.

Multi-month and yearly cards are completed by hand. Sync then clears done, sets the next calendar date, and moves the card out of Done first so Vikunja does not immediately mark it done again.
