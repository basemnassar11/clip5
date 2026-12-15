# Keep an opt-in Archive in SQLite, separate from the HUD history

Clip5 was positioned as "never an endless searchable history", but users want to find values that have already been evicted from Recents. We therefore add an **Archive**: it is off by default, keeps one record per distinct text (first-seen time, last-seen time and a count), is capped at a configurable number of records (1,000 by default), and is reached only through the CLI. It lives in its own SQLite file so it can be searched and evicted without rewriting a whole document on every Capture. Recents and Pins stay in `history.json`, so the HUD's storage and behaviour do not change.

## Considered Options

- **Move Recents and Pins to SQLite too**: rejected. A handful of Entries gain nothing over one atomic JSON file, and it would require a migration.
- **Append-only JSON archive**: rejected. Search, dedup and eviction would mean reading and rewriting the whole file on every Capture.
- **Unbounded archive**: rejected. A permanent record of every copied value is the largest privacy risk Clip5 could take on.

## Consequences

The Archive records only Captures, so Pause, the Sensitive Filter and the Loop Guard all apply. Deleting or clearing Entries on the HUD and adding new filter patterns leave existing Archive records in place. `--archive-clear` is the only way to empty it, and turning the Archive off keeps the file. The file is private (0600), like the other user data.
