# ETL monitoring design

What Studio can show about a Blood ETL run, from the source of Blood ETL at commit `c283edb`. Nothing here has been run from Studio yet.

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

Studio starts `blood-etl run PLAN` and `blood-etl inspect DIR`. For each run it starts, it stores in `.studio.db`:

- plan path, output folder, start time and end time
- exit code and the first 4 KB of standard error
- the final counts from the standard output

This needs no change to Blood ETL and no write to its checkpoint files. It needs the `std.sys.Process` effect in Studio's run adapter, and the user confirms each run.

## Changes to propose to Blood ETL

In order of value:

1. Structured errors with a stable code, the failing step and safe context.
2. Input length, start time and update time in the manifest.
3. A run log in the output folder.
