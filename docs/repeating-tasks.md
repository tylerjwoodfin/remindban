# Repeating tasks

Vikunja's user docs describe what happens when a repeating task is marked done: the next occurrence is created from the recurrence rule. See [Dates & Reminders](https://vikunja.io/help/dates-and-reminders/).

RemindBan stores that rule with the fields Vikunja 2.6 actually accepts on a task:

| `repeat_mode` | Meaning |
| --- | --- |
| `0` | Add `repeat_after` seconds to the previous due date. |
| `1` | Monthly, on the due date's day of the month. `repeat_after` is ignored. |
| `2` | Add `repeat_after` seconds to the completion date instead of the previous due date. |

`repeat_after` is a number of seconds. A week is `604800`. Days and weeks use that field. One month uses mode `1`.

Vikunja 2.6 has no calendar-year mode and no "every N months" mode. RemindBan stores those as a repeat of its own, in the card description, and leaves Vikunja's repeat fields at zero. `remindban sync` advances the due date after the card is marked done: from the previous due date, or from the completion date when the mode is "from completion." Missed intervals are skipped until the next date is today or later. The form says this when you pick a year or several months.

## Phrases

| Phrase | First due date | Vikunja fields |
| --- | --- | --- |
| `tomorrow`, `friday`, `12 Oct`, `2026-10-12` | that day | no repeat |
| `every day`, `daily` | today | mode `0`, 1 day |
| `every 3 days` | today | mode `0`, 3 days |
| `every 2 weeks`, `biweekly` | today | mode `0`, 2 weeks |
| `every 2 tuesdays` | the next Tuesday, including today | mode `0`, 2 weeks |
| `every month`, `monthly` | today | mode `1` |
| `every 2 months` | today | RemindBan calendar months; Vikunja repeat stays off |
| `every december 1` | the next December 1 | RemindBan calendar year |
| `every year` | today | RemindBan calendar year |
| `every 2 weeks from completion` | today | mode `2`, 2 weeks |

The form can override the phrase: match it, do not repeat, an interval, monthly, or from the day you complete it. `--starts-on 2026-11-02` keeps the repeat and changes the first due date.

These are rejected, with a message that says what to use instead:

- `first tuesday of the month` and the other "nth weekday" rules, which Vikunja 2.6 cannot store
- `tomorrow from completion`, because that mode needs an interval

Marking the card done is what makes Vikunja schedule the next copy for a day, week, or monthly rule. The next due date is 11:59pm on that day. If that date is still in the future and the card is sitting in Today, sync moves it back to Backlog.

A multi-month or yearly card is not repeated by Vikunja. Sync does that itself: it clears done, writes the next calendar date, and moves the card to Backlog or Today. In Progress is left where it is. Any other finished card stays on the board.
