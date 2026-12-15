# ADR-003: Ephemeral SQLite WAL Sandbox for `demo.prescriba.net`

- **Status:** Accepted
- **Context:** Recruiters rarely clone repositories locally; they expect a live clickable demo. Connecting a public demo to production PostgreSQL or cloud buckets creates unacceptable privacy and cost risks.
- **Decision:** Deploy `demo.prescriba.net` from this clean-room public repo using an internal SQLite database configured with WAL mode (`busy_timeout=5000`), single multi-threaded Gunicorn worker (`-w 1 -k gthread --threads 4 --preload`), and an `APScheduler` 4-hour automatic reset.
- **Consequences:** Zero extra database cost, zero risk to production data, automatic cleanup of public visitor edits, and identical local zero-config developer experience.
