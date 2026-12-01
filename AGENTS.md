# Agent notes

This repository is the Windows port of the macOS Prism Native MCP. Prism does the
native science; the Python layer composes `.pzc` scripts, dispatches them through
`prism.exe @"script"`, and verifies the resulting archive.

## Layout

- `src/prism_windows_mcp/runtime.py` — Windows transport, evidence, lock, recovery.
- `src/prism_windows_mcp/backend.py` — native operation contract (do not reduce checks).
- `src/prism_windows_mcp/archive.py` — read-only `.prism` verification (`1-6-1`, `1-6-2`).
- `src/prism_windows_mcp/analysis_settings.py` — byte-level descriptive-parameter repack.
- `src/prism_windows_mcp/templates/column_violin_summary_win.prism` — native seed.
- `docs/evidence/` — immutable REA and Craft Anything evidence; regenerate with the
  commands in `docs/recognition/`.
- `tests/test_windows_contract.py` — offline contract tests.
- `tests/test_live_acceptance.py` — live test, skipped unless `PRISM_MCP_LIVE=1`.

## Rules

1. Never write a `.prism` member directly except the documented
   `analysis_settings.write_descriptive_settings` repack; Prism must create and
   recalculate the scientific objects.
2. Never weaken archive verification to make a test pass. Add the observed Windows
   field to the known set only when it is not scientific state.
3. Mutations require a closed target document on Windows. Do not infer a clean
   state from the window title; Prism exposes no reliable dirty flag.
4. Keep the terminal-evidence contract: `COMPLETE! No Errors.` plus the run token.
5. UI-dialog tools stay explicit `NATIVE_ADAPTER_UNAVAILABLE` stubs until a real
   Windows implementation is verified.

## Commands

```powershell
uv sync
uv run pytest
uv run prism-windows capabilities
```
