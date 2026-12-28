# Roadmap

Blood Studio's interface is the native Blood UI (`pkg/ui`). A hand-written web front end is not part of the product.

An item is checked only after it has been built and tested.

## v0.1.0 Stabilization

- [x] `blood lint`, `blood test` and a release build pass on Linux with Blood 0.0.25
- [x] The desktop app builds and opens under a virtual display
- [x] Source and `package.lock` are in git
- [x] CI runs on GitHub
- [x] A result and the run list are bounded by bytes while they are written
- [x] A test proves that SQL Lab cannot change a database, including `ATTACH` and `PRAGMA`
- [x] Databases from untrusted sources are opened with a random hash key
- [x] Integration tests no longer depend on web assets
- [x] README describes the desktop app, how to build it and its limits

## v0.2.0 Data exploration

- [ ] SQL editor with syntax highlighting
- [ ] Table and column completion, schema search
- [ ] Several query tabs
- [ ] Execution time, time limit and cancellation
- [ ] Query plan
- [ ] Paged results, CSV and JSON export
- [ ] Data preview, column types and an error report for imports
- [ ] TSV, JSONL and Parquet import
- [ ] Charts drawn on the desktop: table, big number, bar, line, area, pie, scatter first, then the rest
- [ ] Datasets, saved metrics and calculated columns on the desktop
- [ ] Dashboards: grid, drag, resize, duplicate, filters, cross-filter, refresh

## v0.3.0 Blood ETL monitoring

Studio reads what Blood ETL publishes and runs its command line. It does not transform data or write checkpoints. The data behind each feature is listed in [ETL monitoring design](etl-monitoring.md).

- [x] Run a pipeline through the Blood ETL command line and record the result
- [ ] Pipeline overview and run history
- [ ] Duration, throughput, success and failure rate
- [ ] Error details, rejected rows as a table, log viewer
- [ ] Comparison of two runs
- [ ] Alerts evaluated on a schedule, with history and cooldown
- [ ] Pipeline failure alerts

## v0.4.0 Distribution

- [ ] Linux package
- [ ] macOS Apple Silicon package
- [ ] First-run setup and sample workspace
- [ ] Backup, restore and schema migration for `.studio.db`
- [ ] Installation guide

## v1.0.0 Connectivity

- [ ] PostgreSQL connections
- [ ] Retry and resume a pipeline
- [ ] Scheduling
- [ ] Webhook, Slack and Telegram notifications
- [ ] Performance benchmarks

## Later

Undo and redo, templates, drill-down, annotations, conditional formatting, image and PDF export, dashboard history, lineage and dependency graphs, audit log.

## Constraints in Blood 0.0.25

These come from reading the package sources and documentation, not from running them.

| Constraint | Effect |
| --- | --- |
| No MySQL client package | MySQL is blocked |
| No SMTP package | E-mail notification is blocked |
| `pkg/tls` is pre-alpha and unaudited | PostgreSQL over TLS and HTTPS webhooks carry that warning |
| `ui.desktop` is unsupported on Linux | No native file dialog or system notification there; paths are typed |
| `ui` on Linux has no screen reader, horizontal scrolling or Wayland input method | Wide tables need column paging |
| `ui` canvas draws at most 256 strokes and 128 triangles | Dense charts need triangle meshes or sampling |
| `bsqlite` has no call that interrupts a running step | A time limit can only be checked between rows, and a running query cannot be cancelled |
| `bsqlite` does not support `EXPLAIN` or `EXPLAIN QUERY PLAN` | Query plan is blocked |
| `pkg/parquet` sums and filters columns but has no call that returns rows | Parquet import is blocked |
| Blood has no Intel macOS build | Development on those machines uses a Linux VM |
