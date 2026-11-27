# Handover

Where the work on `discord_announcer` stands, for the next session. Describes
a moment; where it contradicts the code, the code is right. At most 300 lines:
`/push` rewrites it and never appends.

Elsewhere: lasting rules and traps in `CLAUDE.md`, the history in
`CHANGELOG.md`, the user's lasting decisions in `docs/DECISIONS.md` - read
that one only when a task touches it (`grep -n <topic> docs/DECISIONS.md` or
one section), not at session start.

## State

- Version: `0.1.1`, 2026-11-27 (a signed-in user without the permission gets
  403 instead of the login redirect; before that, a station too long for one
  Discord embed is split into numbered posts).
- Not deployed yet: 0.1.1 (includes 0.1.0) - production runs 0.0.25. Prod
  steps: install the new version, restart AA and the Celery workers; no
  migration, no `collectstatic`.
- What the app does today: every row of `AnnouncerConfig` names a
  corporation wallet division, a Discord channel and an interval, and posts
  either the sales or the purchases of that division. One periodic task
  without arguments, `discord_announcer.tasks.discord_announcer_task`, runs
  every few minutes and decides which rows are due; each row posts what came
  after the newest transaction its previous window saw. The page lists the
  rows (read only with `basic_access`, editable with `manage_configs`) and
  has two buttons, "Check tokens" and "Post latest transaction".

## Open

- The split posts (`utilities.split_lines`) are covered by a test only, not
  seen in a real Discord yet: check the first long post after the deploy.
- The 403 is covered by tests only, not seen in a browser on the dev page.

## Dev instance

- Repo `~/aa-dev/working/discord_announcer`, remote
  `https://github.com/fthomas-de/discord_announcer.git` (public), branch
  `master`. Installed editable into `~/aa-dev/venv`.
- Installed (2026-11-26): allianceauth 5.5.0, django-esi 10.0.0, py-cord
  2.8.1; AA-Discordbot is not installed - the suite stands it in, and the
  dev page cannot post.
- Migrations 0001-0008 applied in `aa_dev`.
- One configuration row saved (2026-10-26, not re-checked).
