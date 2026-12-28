# Blood code conventions

Apply to hand-written production code and tests in this repository. Keep the same habits in new packages. Prioritize KISS, YAGNI, single responsibility and then reuse. Pick a pattern only when it makes the next change easier to read.

## Structural limits

- Up to 400 physical lines per file and 50 per function or test, including signatures and braces.
- Up to three parameters. Group related values with a shared lifetime. Avoid generic context bags.
- At most two levels of control flow inside a function. Use early returns and short guard clauses. Avoid else after a return and keep the main path visible.
- One active loop at a time in a function. This includes iterator callbacks. A helper that repeatedly scans the same collection still violates the rule. Index by key once, then use lookups. Streaming batches may delegate to a record reader advancing the same cursor.
- Use meaningful names instead of inline comments, section banners, TODOs or commented-out code. Explain durability assumptions, protocols and design decisions in a design document or a test.
- Use four spaces, blank lines between steps and one statement per line. Wrap long signatures at the return type or effects. Prefer 100 columns where practical. Blood 0.0.25 has no formatter.

## Review checks

- Use snake_case for Blood functions and locals, PascalCase for types and UPPER_SNAKE_CASE for constants. Start functions with verbs and boolean locals with is_, has_, can_ or should_. Include units. Use plural collection names. Avoid one-letter names, abbreviations and generic names like handle, Manager or utils.
- Preserve serialized field names. Use named sizes and protocol constants. Avoid boolean flag arguments that change behavior. Prefer domain variants.
- Pass read borrows by default. Clone only for ownership. Reserve explicit mut parameters for a cursor, accumulator or run state with one owner. Pure transformations do not mutate caller state.
- Bind a typed failure to the action that handles it. Never silently discard an error. Parse external input before use. Keep the CLI responsible for safe error reporting.
- Keep command dispatch, validation, transformation, batch iteration and durable publication separate. Avoid dependency cycles. Domain transforms do not read files or inspect command arguments.
- Test behavior with deterministic, independent fixtures. Include a failing case for regressions. Keep existing compatibility and restart tests intact. Never weaken checks to make a refactor pass.

## Verification

Run `python3 scripts/check_style.py` from the repository root. It checks the common Blood source forms used here. Review callbacks, algorithmic cost, naming, ownership and layering manually. Run `blood lint`, `blood test`, a release build and the affected integration suites in each Blood package. Resolve violations by restructuring the code. Do not add per-file suppressions.
