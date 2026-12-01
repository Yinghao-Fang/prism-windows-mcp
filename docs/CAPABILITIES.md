# Capabilities

Pinned target: **GraphPad Prism 11.2.0 build 346**, 64-bit Windows, installed at `D:\Prism\prism.exe` on the acceptance machine. The document archive format is `1-6-2` (Prism 11.2 writes it; `1-6-1` documents are also read). Classic graph payloads use `PCFFGRA4`.

## Tool matrix

| Tool | Available | Arguments | What it proves |
| --- | --- | --- | --- |
| `prism_capabilities` | yes | — | Installed app, running instance, transport, template hash, Windows limits, analyzed state directory. |
| `prism_discover` | yes | `directory?` | Lists Prism windows and, optionally, inspects every `*.prism` in a directory read-only. |
| `prism_inspect` | yes | `path`, `include_values=false` | Last saved native UUIDs, tables, analyses, graphs, layouts, relationship validity, archive hash. Unsaved edits in an open window are not visible. |
| `prism_read_table` | yes | `path`, `table_id` | Saved observations with precision and UUIDs. |
| `prism_read_analysis` | yes | `path`, `analysis_id` | Parameters, linked inputs and full-precision saved results. |
| `prism_configure_analysis` | yes | `path`, `analysis_id`, `settings`, `expected_sha256?`, `request_id?` | Byte-level descriptive-parameters repack, then Prism reopens, recalculates and saves; parameters and summaries are compared. |
| `prism_create_document` | yes, new path | `path`, `tables[1..16]`, `layout=true`, `request_id?` | Native seed family, imported observations, duplicated families, recalculated analyses, optional grid layout, published archive. |
| `prism_update_table` | yes, closed document | `path`, `table_id`, `table`, `expected_sha256?`, `request_id?` | Replaces observations by UUID; all other tables unchanged; analyses and layouts preserved. |
| `prism_format_graph` | yes, closed document | `path`, `graph_id`, `formatting`, `request_id?` | Script-backed title, axis titles, Y limits/interval and optional color scheme; observations unchanged. |
| `prism_export` | yes, closed document | `path`, `output_directory`, `formats=['pdf','svg']`, `request_id?` | Every graph and layout exported into a fresh directory; file signatures checked. |
| `prism_open_document` | yes | `path`, `request_id?` | Prism holds exactly the target `.prism`; window state observed. |
| `prism_save_document` | yes | `path`, `save_as?`, `request_id?` | Saves the current native state, verifies the archive and descriptive summaries. On Windows the document is closed after verification. |
| `prism_close_document` | yes | `path`, `request_id?` | Saves current state first, then closes; refuses if the window remains. |
| `prism_operation_status` | yes | `run_id` | Durable operation record, step status, Prism log path, output hashes. |
| `prism_request_cancellation` | yes | `run_id` | Writes a cancellation request; checked before the next native dispatch. Does not kill Prism. |
| `prism_recover` | yes | — | Clears quarantine only when the exact recorded script/log/token prove termination. Never retries. |
| `prism_add_table` | yes, closed document | `path`, `table`, `request_id?` | Duplicates a native family, imports a new table, verifies one new table/graph/analysis and unchanged originals. |
| `prism_create_layout` | yes, closed document | `path`, `graph_ids`, `layout{rows,columns,title,orientation}`, `request_id?` | Native grid layout with exactly the requested linked graphs, one per cell. |
| `prism_recalculate` | yes, closed document | `path`, `request_id?` | Native `RecalcAll`, layout refresh, observation tables unchanged, summaries verified. |
| `prism_export_table` | yes, closed document | `path`, `table_id`, `output_path`, `request_id?` | Exact CSV of saved observations at saved precision, written atomically. |
| `prism_format_native_graph` | **no** | — | Returns `NATIVE_ADAPTER_UNAVAILABLE`. Depended on macOS Accessibility dialogs. |
| `prism_create_graph` | **no** | — | Returns `NATIVE_ADAPTER_UNAVAILABLE`. Use `prism_add_table` for a new family. |
| `prism_place_graph` | **no** | — | Returns `NATIVE_ADAPTER_UNAVAILABLE`. |
| `prism_align_layout` | **no** | — | Returns `NATIVE_ADAPTER_UNAVAILABLE`. |
| `prism_compose_overlay_layout` | **no** | — | Returns `NATIVE_ADAPTER_UNAVAILABLE`. Marquee/group selection not ported. |
| `prism_resize_object` | **no** | — | Returns `NATIVE_ADAPTER_UNAVAILABLE`. |
| `prism_annotate_layout` | **no** | — | Returns `NATIVE_ADAPTER_UNAVAILABLE`. OCR label placement not ported. |

## Document model

- **Column, two groups per table.** Each table needs at least three numeric observations per group. `create_document` accepts 1–16 tables with unique names.
- **Native family.** One data sheet → one classic violin graph → one `DESCRIPTIVE_STATISTICS` analysis. `DuplicateFamily` preserves the 1:1:1 relationship.
- **Seed.** `templates/column_violin_summary_win.prism` is a synthetic two-group Column document opened, recalculated and saved by Prism 11.2.0.346 on Windows. It contains one table, two columns, one classic violin graph, one descriptive analysis and no layouts. SHA-256 is reported by `prism_capabilities`.
- **Layouts.** Native grid layouts only. `layout: true` creates `ceil(n/2) × min(2, n)` cells and titles the layout `Overview`.
- **Formats.** `.prism` and `.prismt` are ZIP archives. `.pzfx`, `.pzt` are not read as archives. Only `prism`, `svg` and `png` export formats are exposed, matching the upstream contract.

## Windows-specific limits

- **Open documents are refused for mutation.** Prism exposes no saved/edited flag, so the server cannot prove an open document is saved. Mutations return `UNSAVED_CHANGES` while the target is open. Read-only inspection reads the last saved archive and does not see unsaved window edits. Save and close explicitly.
- **A script `Close` discards unsaved edits.** `prism_save_document` and `prism_close_document` always save before closing.
- **No dirty-state detection.** `windows()` reports `edited: null` by design. Treating unknown as dirty is the safe contract.
- **No native dialog automation.** The seven UI tools above fail closed instead of guessing control identities in WebView2/classic-graph windows.
- **ANSI script encoding.** Scripts are written in the system code page (`cp936` here), not UTF-8, because Prism decodes `.pzc` files as ANSI. ASCII-only content is unaffected.
- **Color schemes.** No color-scheme list is claimed on Windows; `prism_capabilities` returns `[]`. `ApplyColorScheme` is emitted only when the caller supplies a name.

## Evidence boundary

A successful call means Prism wrote its own terminal log (`COMPLETE! No Errors.`), the per-run token file matched, every expected output was nonempty and fresh, and the published archive re-read successfully. Classic graph and layout binaries remain opaque; structural checks cover JSON bindings, observations, analysis parameters/results and layout link identities, not pixel appearance. Review exported figures yourself.
