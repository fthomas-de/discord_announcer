# Decisions

The user's decisions on `discord_announcer` that hold for good and cannot be
seen in the code, sorted by topic. No session dates: an entry says what holds
and why. When a decision changes, its entry is replaced; superseded entries
are deleted. Not read at session start - look things up with `grep` or by
section.

## Posting

- One periodic task without arguments decides what is due; each row carries
  its own interval. Replaces the earlier periodic tasks with arguments, one
  per variant.
- A row's window is a watermark (`last_transaction_id`), not a time span:
  ESI caches the transactions for up to an hour, and a time window lost
  sales. Only a row's first window, after creation or reactivation, is cut by
  time.
- Never more often than once an hour; a failing row waits one interval
  before the next attempt.

## Sales or purchases

- Each row posts either the sales or the purchases of its division (default
  sales). Both at once means two rows, not a third choice.
- The watermark keeps counting every transaction: a row switched from sales
  to purchases posts only purchases newer than its last run, nothing older.

## Token

- corptools' `get_corp_token` with the wallet scope and the roles CEO,
  Director, Accountant, Junior_Accountant - the same choice corptools makes
  for its own wallet sync. It needs the roles scope on the token.

## Permissions

- Chosen out of three options (a separate permission, restricting to the
  user's own corporations, superusers only): `basic_access` shows the page
  read only, `manage_configs` together with it allows saving, removing and
  both buttons. No restriction by corporation, on purpose.
- A logged-in user without the permission gets 403, not the login redirect -
  in every eos app alike.
- Both buttons have a 60 second cooldown per user and button.
- The raw exception text stays in the "reading the wallet failed" message.

## Buttons

- Both work on saved rows and run in the request. "Check tokens" reads each
  wallet once without cache and without posting. "Post latest transaction"
  follows each active row's kind and leaves `last_run_at` alone.

## Language

- No translation catalogue: no `de` or other catalogue is wanted. Page
  strings stay marked for gettext. Discord messages stay English
  (`CLAUDE.md`, *Code*).

## Repository

- The GitHub repository is public, and `CLAUDE.md` and `docs/` in it, with
  dev paths and the database name, are fine there - as in the other eos apps.
