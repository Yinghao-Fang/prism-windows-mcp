# Operations

This server drives a licensed interactive GraphPad Prism 11.2 installation. Every mutation is a native Prism script, not a Python edit of the scientific objects.

## Document-state rules

Prism 11.2 on Windows keeps an open project locked. Other processes cannot read the `.prism` file until Prism releases it, and Prism does not expose a reliable saved/edited flag to automation.

The server therefore follows a strict rule:

1. A document open in Prism is treated as having unsaved changes for any mutation.
2. Read-only inspection reads the last saved archive. Unsaved edits in the open Prism window are not visible, and this is not a claim that the on-disk state is current.
3. `prism_inspect`, `prism_read_table`, `prism_read_analysis` and `prism_export_table` may read the saved archive while the document is open; every mutating tool refuses it with `UNSAVED_CHANGES`.
4. `prism_save_document` saves the current native state and closes the document; `prism_close_document` does the same and verifies the window is gone.
5. After that the document is a closed checkpoint and may be mutated.

## Operation lifecycle

```
request → capability/version gate → operation lock → _prepare checkpoint
        → compose .pzc → dispatch prism.exe @"run.pzc"
        → terminal evidence + token → output freshness
        → reopen archive read-only → semantic verification
        → publish atomically → release lock
```

Each step writes a durable record under `%LOCALAPPDATA%\PrismMCP\state\runs\<run_id>\`:

- `operation.json` — kind, status, inputs fingerprint, steps, result/error.
- `step-NN/run.pzc` — exact script sent to Prism (system code page).
- `step-NN/run.log` — Prism's own controller log.
- `step-NN/completed.txt` — per-run token written by Prism through `OpenOutput`/`WText`.
- `step-NN/engine-version.txt` — `WVersion` output (`Prism 11.2.0 (346) Win ...`).
- `input.prism`, `original.prism`, `working.prism` — opened copy, tamper reference, Prism save target.
- `observations-N.csv`, `provenance-N.json` — imported observations and their provenance.

## Completion evidence

A step succeeds only when all of these hold:

1. Prism's log ends with `COMPLETE! No Errors.` (CRLF tolerated).
2. `completed.txt` contains exactly the run token.
3. Every expected output exists, is nonempty and was refreshed after dispatch.
4. The published archive re-reads under the archive verifier.
5. Prism's script controller is gone.

If the log ends with `PROBLEM! Not completed because of error.`, the server records the log tail, dismisses **only** the script dialog naming that exact script, waits for the launcher/controller to clear, and raises `PRISM_SCRIPT_ERROR`.

## Lock, concurrency, cancellation

- One named lock file serializes native operations: `%LOCALAPPDATA%\PrismMCP\Control\prism.lock` (`msvcrt.locking`, released on process exit).
- An `inflight.json` checkpoint arms quarantine before dispatch. It is removed only after verified cleanup.
- `prism_request_cancellation` writes `cancel.request`; it is honored before the next dispatch and in publish paths, but it cannot interrupt a script Prism is already running. Native interruption is not guaranteed.
- A timeout raises `PRISM_TIMEOUT` and leaves quarantine armed.

## Recovery

`prism_recover` does not retry, republish, or mark a failed mutation successful. It:

1. Reads the inflight checkpoint and identifies the owned run and latest step.
2. Verifies the recorded script bytes (SHA-256), token prefix, and canonical evidence paths.
3. Requires the Prism log to predate the dispatch and to end in a terminal marker.
4. Requires the completion token to match when claiming completion.
5. Dismisses only the error dialog naming the owned script, when applicable.
6. Re-reads all evidence before writing recovery records, then clears `inflight.json`.

If evidence is missing, ambiguous or changed, quarantine remains and the call fails closed.

## Save, close, Save As

- `prism_save_document(path)` with no `save_as`: if the document is open, the server saves and releases it first; then it opens a checkpoint copy, runs `RecalcAll`, refreshes layouts, saves the target, verifies observations and summaries, and closes. The returned `saved_and_closed` is always true on Windows.
- `prism_save_document(path, save_as=new_path)`: refuses an existing destination, copies the source as a separate checkpoint, saves the copy through Prism, publishes it atomically, and leaves both originals untouched. The source is saved and closed first if it was open.
- `prism_close_document(path)`: saves the current state before closing. A dirty document is therefore preserved, not discarded.

## Paths and encoding

- The server stages scripts and checkpoints under `%LOCALAPPDATA%\PrismMCP` (ASCII path by default).
- Prism reads `.pzc` scripts in the Windows ANSI code page. Scripts are written in `locale.getpreferredencoding(False)` (`cp936` on this machine), so Chinese table names, column labels, graph titles and document paths survive.
- CSV imports are written in the same code page; the observation values remain exact decimal text.
- `PRISM_MCP_APP` selects the Prism executable. `PRISM_MCP_STATE_DIR` overrides the state root. `PRISM_MCP_CONTROL_DIR` overrides the lock/quarantine root.
- Prism script paths containing spaces are rejected unless an 8.3 short name exists; default state directories do not contain spaces.

## Security boundary

- The MCP surface exposes only the described scientific and document operations. There is no generic shell, script execution or arbitrary file write tool.
- Scripts are generated by the backend, not supplied by the client.
- Document writes are atomic (`os.replace` after a staged copy). Creation uses a hard link so an existing target is never overwritten.
- Operation records can contain document paths, observation values and diagnostic text. Review them before sharing.
