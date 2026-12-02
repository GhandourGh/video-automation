# ADR 0008: SQLite first, Postgres later
Status: accepted 2026-12-02
One machine, one worker, ~1 video/day: SQLite (WAL) needs no server, backs up as one file, and runs on the Mac.
Schema is kept portable. Move to Postgres when a second worker or a hosted dashboard needs concurrent writes.
Supersedes the Postgres choice in ADR 0001 for Phase 1.
