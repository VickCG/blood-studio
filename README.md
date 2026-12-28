# blood-studio

A local-first workspace for exploring data and monitoring [Blood ETL](https://github.com/anomalyco/blood) pipelines. It is written in Blood, with a native desktop app built on the Blood `ui` package and a local HTTP API.

**Status: experiment.** There is no release. Read the limitations before using it on data you care about. The [roadmap](docs/roadmap.md) lists what is planned.

## What works

### Desktop app

| Area | Support |
| --- | --- |
| Data sources | SQLite files (`.db`, `.sqlite`, `.sqlite3`) in one data folder, and CSV import into a new table |
| SQL Lab | Pick a database or table, run a read-only query, page through the result, save the query, reopen one from history, save the result as a dataset |
| Charts | Table, bar, line, pie and big number, with count, sum, average, minimum or maximum, up to five saved filters and grouping by time from hours to years |
| Dashboards | Create a dashboard, add up to 12 saved charts to it and filter what it shows |
| Deleting | Datasets, charts, dashboards, queries and alerts, each after a confirmation |
| Alerts | Compare the value of a query with a threshold. Checked when the page opens or on request |
| ETL runs | Name, kind and saved state of each Blood ETL output folder |

### HTTP API

The API reaches further than the desktop app in places: TSV and JSON Lines upload, rejected rows of a run, recorded pipeline runs, and optional admin and viewer tokens. No user interface for these ships yet.

## Build

Blood 0.0.25 runs on Linux x86-64 and arm64 and on Apple Silicon. It has no Intel macOS build, so use a Linux machine there. Only Linux x86-64 has been tried.

On Ubuntu 24.04, install the graphics packages, then put the headers and library of [wgpu-native](https://github.com/gfx-rs/wgpu-native/releases) `v29.0.1.1` in `/usr/local/include/webgpu` and `/usr/local/lib` and run `sudo ldconfig`. The compiler refuses native headers outside the system paths. [The CI workflow](.github/workflows/ci.yml) has the exact commands.

```sh
printf '#!/bin/sh\nexec clang-19 -DUI_LINUX_HAS_WGPU=1 "$@"\n' > wgpu-cc
chmod +x wgpu-cc
export BLOOD_CC="$PWD/wgpu-cc"
blood pkg fetch
blood build --release studio.desktop.main -o blood-studio-desktop
blood build --release studio.main -o blood-studio
```

## Run

```sh
mkdir -p data
./blood-studio-desktop --data data --runs runs
./blood-studio --data data --runs runs
```

The desktop app needs an X11 or Wayland session. The server listens on `http://127.0.0.1:8787`.

| Option | Meaning |
| --- | --- |
| `--data DIR` | Required. Folder with the database files. Studio keeps its own objects in `DIR/.studio.db` |
| `--runs DIR` | Folder whose subfolders are Blood ETL output directories |
| `--web DIR` | Server only. Folder with static files to serve. None ships |
| `--port N` | Server only. Default 8787 |
| `--all-interfaces` | Server only. Listen beyond this machine. Needs `STUDIO_TOKEN` |

### Run a pipeline

```sh
./blood-studio run plans/sales.json --data data --etl /usr/local/bin/blood-etl
```

Studio starts `blood-etl run` in the folder of the plan, waits for it and records the result in `DIR/.studio.db`. `--etl` takes a command on `PATH` or an absolute path, and defaults to `blood-etl`. The exit code is the one Blood ETL returned. `GET /api/pipeline-runs` returns the recorded runs and their totals to an admin. The API cannot start a run.

`GET /api/pipeline-runs/{first}/against/{second}` returns two runs and what changed between them. A change is null when either run lacks the number. `GET /api/pipeline-alerts` lists each plan that has failed since it last completed, with the number of failures. No message is sent, and the desktop app does not show alerts or comparisons yet.

A pipeline is identified by its plan path. `./plan.json` and `plan.json` are the same plan, but a relative and an absolute path to one file count as two.

Blood ETL receives only `PATH`, `HOME` and the PostgreSQL connection variables, never the Studio tokens.

| Environment variable | Meaning |
| --- | --- |
| `STUDIO_TOKEN` | Server admin token. When unset, everyone who can reach the server is an admin |
| `STUDIO_VIEWER_TOKEN` | Optional token that can only view saved dashboards, charts and runs |

## Safety

- Queries open the database read-only and accept one reading statement. Uploading a CSV creates a new table and never replaces one.
- By default the server listens on the loopback address and refuses other `Host` names and cross-origin requests.
- Traffic is plain HTTP. Do not expose it to an untrusted network. Put a TLS proxy in front of it if you must reach it remotely.
- A viewer can read every row of any dataset behind a saved chart, including by adding filters. Roles are not row or column security.

## Limitations

- SQLite only. There is no PostgreSQL, MySQL or warehouse connection.
- Charts have no area or scatter form yet. Dashboards cannot be resized or rearranged, and their filters are not saved.
- Alerts are not scheduled and send no message.
- The desktop app shows the first 8 columns of a result and does not scroll sideways. The query box is one line, and a query runs on the interface thread.
- The server handles one request at a time and queries have no time limit, so a heavy query delays everyone.
- A result holds at most 10,000 rows or about 4 MB. A request body, including a CSV upload, is at most 8 MB.
- No scheduled reports, e-mail or chat notifications, user accounts or row-level security.

## Tests

```sh
blood lint
blood test
blood build --release studio.main -o blood-studio
python3 tests/studio_test.py
python3 scripts/check_style.py
```

Set `STUDIO_BINARY` to test a binary stored elsewhere. Python is only a contributor tool.

## License

[MIT](LICENSE)
