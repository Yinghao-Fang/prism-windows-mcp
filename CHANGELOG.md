# Changelog

## 0.1.0 — 2026-12-01

First Windows port of the Prism Native MCP contract.

### Added

- Local stdio MCP server for GraphPad Prism 11.2.0 build 346 on 64-bit Windows.
- Windows transport: write a Prism `.pzc`, launch `prism.exe @"script"`, verify
  Prism's terminal log plus a per-run token, then re-read the saved `.prism`.
- Document discovery through `psutil` open-file handles; modal/script dialog
  detection and exact-dialog dismissal through Win32 enumeration.
- Native operations: create document, add table, update table, recalculate,
  create grid layout, configure descriptive analysis, script-backed graph
  formatting, export PDF/SVG/PNG, exact CSV table export, open/save/close.
- Archive support for `1-6-1` and Windows `1-6-2`, including the Windows
  `maxWidth` replicate field.
- Save-before-close semantics for Windows, where a script `Close` discards
  unsaved edits.
- ANSI code-page script and CSV encoding so non-ASCII paths and titles survive.
- Operation records, run IDs, lock, quarantine and evidence-based recovery.
- Windows-normalized native seed `templates/column_violin_summary_win.prism`.
- Offline contract tests and an opt-in live acceptance test.
- Reverse-engineering evidence from REA 7.0.0 and Craft Anything 0.6.1.

### Known limits

- Seven UI-dialog tools return `NATIVE_ADAPTER_UNAVAILABLE` on Windows.
- Version gate is strict until `PRISM_MCP_ALLOW_UNTESTED_VERSION=1` is set.
- Color-scheme names are not enumerated.
- Exact rendered appearance is a manual review step.
