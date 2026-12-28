# ETL monitoring design

What Studio can show about a Blood ETL run, from the source of Blood ETL at commit `c283edb`. The last section of the design says what has been run from Studio.

## What Blood ETL publishes

| File or output | Fields |
| --- | --- |
| `manifest.json` | `version`, `source`, `plan_id`, `offset`, `parts`, `rows`, `rejected`, `filtered`, `checksum`, `seal`, `complete` |
| `watermark.json` | `version`, `source`, `last_id`, `parts`, `rows`, `checksum`, `seal` |
| `reject-N.jsonl` | Typed runs: one object per line with `row`, `code`, `column`. Other runs: one row number per line |
| Exit code | 0 success, 1 run error, 2 invalid plan or usage, 3 completed with rejects |
| Standard error | One line with a general code such as `E_PIPELINE` |

`source` is `device:inode:length:changed_ns` of the input file, so `offset` divided by the length gives the progress of a pipeline run. This reads an internal format. Blood ETL should document it, or publish the input length as its own field, before Studio depends on it.

A job with a `source` key keeps its manifest in `state/staged`, one level below the folder a plain run uses.

## Where each feature gets its data

| Feature | Source | Status |
| --- | --- | --- |
| Rows, rejected, filtered, parts, complete | Manifest | Available |
| Progress percent | `offset` and `source` | Available, depends on the note above |
| Rejected rows as a table | Reject files | Available. Rows hold no input values |
| Error summary by code and column | Typed reject files | Available |
| Start, duration, exit code, error line | Not published | Studio records them when it starts the run |
| Run history, success rate | Not published. A manifest is overwritten by its run | Studio records each run it starts |
| Throughput | Rows and duration | Follows duration |
| Comparison of two runs | Two recorded runs or two folders | Follows history |
| Log viewer | Standard error | One line per failed run until Blood ETL writes a log |
| Why a run failed | Standard error | Needs more specific error codes in Blood ETL |

A run started outside Studio shows its counts only. File modification times could estimate its duration, but they miss the time before the first part and are close to zero for a run with one part. Studio does not show an estimate as a duration.

## Design

`blood-studio run PLAN` starts `blood-etl run` in the folder of the plan. The HTTP server answers one request at a time, so a run started through it would block every other request until the pipeline ended. The server only reads the history, and no network client can start a process.

For each run Studio stores in `.studio.db`:

- plan path, start time and duration
- status, exit code and the first 4 KB of standard error
- rows, rejected and filtered from the standard output. A count that Blood ETL did not print stays null

A row is written as `running` before the process starts. It keeps that status if Studio is stopped before the pipeline ends.

This needs no change to Blood ETL and no write to its checkpoint files. It uses the `std.sys.Process` effect, and typing the command is the confirmation. The output folder is not recorded, because it is inside the plan and Studio does not parse plans.

The integration tests use a stand-in program. A local Blood ETL build was also run by hand on Linux x86-64, with version 2 pipeline plans that succeeded, rejected a row and failed validation. Status, exit code, counts and error line were recorded as above, and `rows` counts input rows, including filtered and rejected ones. Job, stream and table plans have not been tried.

A failure alert is derived from the history and is not stored. A plan has one while it has a failed run newer than its last completed run, where completed means succeeded or rejected. A run left as `running` neither raises nor clears it. A plan that stops being run keeps its alert.

## Changes to propose to Blood ETL

In order of value:

1. Structured errors with a stable code, the failing step and safe context.
2. Input length, start time and update time in the manifest.
3. A run log in the output folder.
