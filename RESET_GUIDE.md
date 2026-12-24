# CoopSync AI local reset

Sign out, close all portal tabs and desktop capture tools, and stop both
server terminals with Ctrl+C. Double-click `reset_coopsync.bat` beside
`start_coopsync.bat`. Review the database path, counts and backup location.
Enter 0 to exit or type the exact confirmation shown for your choice.

| Option | Confirmation | What changes |
|---|---|---|
| 1 | RESET ATTENDANCE | Removes daily attendance and attendance CSVs. Keeps accounts, training data and prior risk assessments. Recalculate predictions after entering fresh data. |
| 2 | RESET STUDENTS | Also removes student accounts, face samples, labels, trained models, certificates, learning records, skills, applications and risk history. Keeps non-student accounts, institution settings, courses and job listings. Resets course counters. |
| 3 | RESET FACTORY | Clears all of the above plus all accounts, institution settings, courses and jobs. On restart, default institution settings return. Register a new administrator. |

Start with `start_coopsync.bat`. Avoid syncing any pre-reset offline attendance
from browser storage. The tool only supports the default local SQLite setup.
It does not erase configuration secrets, external databases, browser data,
exported reports, old backups or cloud and version-control history.

## Recovering a backup

Each confirmed operation saves a complete SQLite snapshot and the files
affected by that operation under `%LOCALAPPDATA%\CoopSyncAI\Backups`.
The folders contain private records, potentially including face images.
Restrict access and keep them outside the repository. The manifest records
the previous catalog setting and SHA-256 checksums. Do not share backups.

1. Stop the application again. Make a separate copy of the current database,
   its sidecar files and any new records or samples you want to keep.
2. Check the selected backup's manifest. Restore the database and affected
   files together from the same backup. A full database restore replaces
   changes made since that snapshot.
3. Move the current `coopsync.db`, `coopsync.db-wal`, `coopsync.db-shm` and
   `coopsync.db-journal` files, if present, out of `CoopSyncAI/backend`.
   Do not pair a restored database with stale sidecars.
4. Copy the backup's files except `manifest.json` into the project using
   the same relative paths. Keep newly enrolled samples separate when
   restoring a previous classifier and label set.
5. If the manifest says `demo_disabled` is false, move the
   `CoopSyncAI/backend/.no_demo_catalog` marker out of the project if present.
   If true, ensure that empty marker file exists.
6. Restart and check the roster, accounts and course catalog.
