# Verification

Dated acceptance record for this port. It records what was actually observed on the build and machine below, not a general compatibility claim.

## Environment

| Fact | Value |
| --- | --- |
| Host | Windows, x86-64 |
| GraphPad Prism | 11.2.0.346 (`D:\Prism\prism.exe`, file version `11.2.0.346`) |
| Prism installer record | `GraphPad Prism 11.2.0.346`, install location `D:\Prism\` |
| Python | 3.12.10 |
| Server package | `prism-windows-mcp` 0.1.0, MCP SDK `mcp==2.1.1` |
| Seed | `templates/column_violin_summary_win.prism`, 16,911 bytes, format `1-6-2`, SHA-256 `9cd7eeb8222d030ff4080f21d0ed63a52f39107e804153cb8e9ce924b7e983a6` |
| Date | 2026-12-01 |

## Live native acceptance

All checks below ran against a licensed, interactive Prism 11.2.0.346 on this machine, through the MCP backend and the Windows `.pzc` transport.

| # | Check | Evidence | Result |
| --- | --- | --- | --- |
| 1 | Open the macOS-authored upstream seed in Windows Prism | Prism window title changed to `seed.prism:observations`; `Save` rewrote the archive | opened, recalculated, saved |
| 2 | Archive upgraded by Prism | `document.json`: `createdBy` Mac 11.1.0.218, `modifiedBy` Win 11.2.0.346; `formatVersion` `1-6-1` to `1-6-2` | observed |
| 3 | Run a `.pzc` through `prism.exe @"script"` | `probe.txt` written; `<script>.log` ends `COMPLETE! No Errors.` | passed |
| 4 | Script command forms | quoted `OpenOutput "path", clear`, `WVersion`, `WText`, `GoTo G, 1`, `GoTo D, 1`, `DuplicateFamily`, `Import`, `CreateLayout`, `Export*`, `Save`, `Close` | passed |
| 5 | `prism_create_document`, 2 tables, layout | 2 tables / 2 graphs / 2 analyses / 1 layout; format `1-6-2`; exact observation match for 4 datasets | passed |
| 6 | `prism_export` | PDF/SVG/PNG for 2 graphs and 1 layout; 9 files; `%PDF`, `<svg`, PNG signature checks | passed |
| 7 | `prism_update_table` | exact values, max absolute error `0.0`; other tables unchanged; layout bindings preserved | passed |
| 8 | `prism_add_table` | exactly one new table + graph + analysis; existing tables unchanged | passed |
| 9 | `prism_create_layout` (1x3) | one new layout linked to three requested graph UUIDs | passed |
| 10 | `prism_recalculate` | observation tables unchanged; descriptive summaries re-verified | passed |
| 11 | `prism_configure_analysis` | descriptive parameters repacked; Prism reopened, recalculated and saved; confidence 95, 10 significant digits | passed |
| 12 | `prism_export_table` | exact saved-precision CSV bytes | passed |
| 13 | `prism_open_document` / `prism_close_document` | window path observed; close saved and released | passed |
| 14 | `prism_save_document` (same path) | saved and closed; archive and summaries re-verified | passed |
| 15 | `prism_save_document` (Save As) | new archive published; source preserved; destination existing refused | passed |
| 16 | Non-ASCII workflow | `D:\skill大全\...\中文文档.prism` created, inspected, opened and closed; table `中文数据`, columns `对照`/`处理`, units `毫克` | passed |
| 17 | Error path | invalid first command produced `ERROR! STOPPED!`; runtime recorded `PROBLEM! Not completed because of error.`, dismissed only the owned dialog, left no quarantine | passed |
| 18 | MCP stdio handshake | `initialize` result; `tools/list` returns 27 tools | passed |
| 19 | Offline contract tests | `uv run pytest` | 11 passed, 1 skipped (live) |
| 20 | Open-document state semantics | open target: `prism_inspect` reads last saved archive; `prism_recalculate` returns `UNSAVED_CHANGES`; `prism_save_document` saves, closes and re-inspects | passed |

## Archive and seed checks

- `read_project` accepted the Windows-saved `1-6-2` archive after adding the version and the Windows `maxWidth` replicate field to the verifier; it reported 1 table, 1 graph, 1 analysis, 0 layouts and `prism_version` `11.2.0.346`.
- A two-table Windows document contains ten datasets: per table, two column-title text sets, two `y_single` value sets and one row-title text set. The reader's value-type checks passed unchanged.
- The seed was produced by opening the upstream macOS seed in Windows Prism 11.2, recalculating and saving. `createdBy` remains macOS; `modifiedBy` is Windows 11.2.0.346. The scientific objects are native and the format is the Windows one.

## Cross-checks outside the MCP

- **REA** static evidence: PE imports/resources/artifact inventory for `prism.exe`, managed identity and member summary for `UILib.dll`, desktop-application inventory for the install directory. See [`recognition/REA-EVIDENCE.md`](recognition/REA-EVIDENCE.md) and [`evidence/MANIFEST.json`](evidence/MANIFEST.json).
- **Craft Anything** 0.6.1 deep mode: `core_target_triage`, `core_overview_show` and `managed_assembly_show` against `prism.exe` and `UILib.dll`. See [`recognition/CRAFT-ANYTHING-EVIDENCE.md`](recognition/CRAFT-ANYTHING-EVIDENCE.md).

## Not verified here

- The seven native-dialog tools (`prism_format_native_graph`, `prism_create_graph`, `prism_place_graph`, `prism_align_layout`, `prism_compose_overlay_layout`, `prism_resize_object`, `prism_annotate_layout`) are not ported and raise `NATIVE_ADAPTER_UNAVAILABLE`. They were not exercised.
- Confidence level 90 and 6 significant digits in `prism_configure_analysis` follow the same verified path as 95/10 but were not separately measured.
- Color-scheme names were not enumerated; `prism_capabilities` returns an empty list and `ApplyColorScheme` is emitted only with a caller-supplied name.
- Exact rendered appearance of exported figures, fonts and pixel layout was not compared against a reference figure.
- No other Prism build or architecture was tested. The version gate pins `11.2.0` build `346`.
- Parallel Prism instances, a first-run unlicensed Prism, and a machine without a configured Prism installation were not exercised end to end.

## Reproduce

```powershell
cd D:\skill大全\MCP\prism-windows-mcp
uv sync
uv run pytest
uv run prism-windows capabilities

$env:PRISM_MCP_LIVE = "1"
$env:PRISM_MCP_LIVE_TARGET = "D:\prism-test\acceptance.prism"
uv run pytest tests/test_live_acceptance.py -s
```

Native acceptance creates or replaces only the configured `PRISM_MCP_LIVE_TARGET` and its `-export` directory.
