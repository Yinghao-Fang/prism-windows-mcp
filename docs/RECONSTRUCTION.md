# Reconstruction

What was reverse engineered, what was rebuilt, and how the rebuild was checked. The target is GraphPad Prism 11.2.0.346 on Windows; the reference implementation is the macOS `Prism Native MCP` in `D:\skill大全\MCP\Prism-mcp`.

## 1. Target inventory

`D:\Prism` contains a 108,808,984-byte `prism.exe` (native PE32+ x64, MFC, imports `BridgeCLR.dll`, `Core.dll`, `ole32`, `oleacc`, `WebView2Loader`, FreeImage), a native `Core.dll` (318,744 bytes, no CLR header), `BridgeCLR.dll` (C++/CLI mixed-mode, managed metadata with 3,966 typedefs), `UILib.dll` (managed .NET Framework 4.8 WPF, AnyCPU; 223 types, 1,721 methods per Craft Anything), and WebView2 runtime DLLs.

Registry and file associations:

- `.prism` → `Prism.DocumentBundle`.
- `.pzc` → `Prism.Script` → `"D:\Prism\prism.exe" "%1"`.
- `Prism.Command` CLSID has a `LocalServer` of `"D:\Prism\prism.exe" /Automation` and an `OLE32` in-proc handler, but **no TypeLib** and no `Programmable` key.
- `Prism.Document` is an OLE document server (`StdFileEditing`, verb `&Edit`), not a general application automation API.

The decisive discovery is the script surface: `D:\Prism\ScriptHelper.rtf` documents `Open`, `Save`, `Close`, `RecalcAll`, `GoTo`, `ClearTable`, `Import`, `DuplicateFamily`, `SetSheetTitle`, `SetGraphTitle`, `SetAxisTitle`, `SetAxisLimits`, `ApplyColorScheme`, `CreateLayout`, `ExportPDF/SVG/PNG/TIF/JPG/BMP/WMF/EMF/EPS`, `ExportAllPDF`, `ExportTable`, `OpenOutput`, `CloseOutput`, `WText`, `WVersion`, `CreateLog`, `ForEach`, `Exit`. The same command vocabulary is embedded in `prism.exe` (UTF-16LE) with the terminal strings `COMPLETE! No Errors.` and `PROBLEM! Not completed because of error.`.

## 2. REA phase

REA 7.0.0 ran the static, Windows-capable providers:

| Command | Finding |
| --- | --- |
| `inspect-pe-imports prism.exe` | 49 imported libraries, `BridgeCLR`/`Core` first-party, OLE/ODBC/WebView/FreeImage dependencies; no CLR directory in the host. |
| `inspect-pe-resources prism.exe` | Full resource inventory: icons, dialogs, menus, string tables, version info. |
| `inspect-pe-artifact` (`inspect-artifact`) | PE identity, hardening and artifact inventory for the 108 MB image. |
| `inspect-managed-artifact UILib.dll` | Managed PE/CLI identity. |
| `inspect-managed-members UILib.dll --detail summary` | Type/method inventory with complete evidence retained. |
| `inspect-desktop-application D:\Prism` | Runtime candidates from bounded directory/header observations. |

REA's Windows provider cannot drive UIA: `observe_native_ui` and `capture_native_ui_scenario` are macOS-only, and desktop capture/state is Linux/X11. The playbook records that boundary instead of pretending otherwise. The MCP therefore uses Win32 window enumeration plus Prism's own script controller for state.

Evidence files and hashes: [`recognition/REA-EVIDENCE.md`](recognition/REA-EVIDENCE.md).

## 3. Craft Anything phase

Craft Anything 0.6.1, deep mode, against the same install:

- `core_target_triage prism.exe` — PE, x86_64, stripped, single entry point `0x140038ae1`, 49 libraries, no packer conclusion; recommends `core_overview_show`, function/string inventories.
- `core_overview_show prism.exe` — 50,000 functions (analysis cap), 200,397 strings, 2,385 imports, 614,677 basic blocks, 3,663,775 instructions, 1,977 unresolved indirect jumps. This established the app's size and the fact that a full native decompilation is out of scope for a transport port.
- `managed_assembly_show UILib.dll` — `dotnet-framework`, IL-only, AnyCPU, .NET Framework 4.8, 223 types, 11 assembly references.

The reconstruction strategy that follows is **clean-room at the feature boundary, not a binary clone**: reproduce the MCP contract with Prism as the execution engine. Attempting to reimplement Prism's statistics and graph rendering would change the science and was rejected.

Evidence files and hashes: [`recognition/CRAFT-ANYTHING-EVIDENCE.md`](recognition/CRAFT-ANYTHING-EVIDENCE.md).

## 4. Live transport reconstruction

The upstream macOS runtime dispatched scripts through Apple Events and read window state through Accessibility. The Windows runtime replaces exactly that seam:

| Upstream seam | Windows replacement |
| --- | --- |
| `osascript` open-script dispatch | `subprocess.Popen([prism.exe, '@<absolute .pzc>'])`; relative/space paths rejected or shortened |
| `AXDocument` for open document path | `psutil` open-file handles of every `prism.exe` process, filtered to `.prism`/`.prismt` |
| `AXModal` / script-controller windows | Win32 `EnumWindows` for `#32770`, `IPMainClass11`, `PrismWaitingTip`; dialog text via child statics |
| `edited` tri-state | `null` always; open documents are refused for mutation |
| AppleScript error-dialog press | detect `ERROR! STOPPED!` plus the owned script path, press the `Close` button |
| `fcntl.flock` | `msvcrt.locking` on byte 0 of `prism.lock` |
| Info.plist version | `GetFileVersionInfo` → `11.2.0` / `346`, with a registry and Program Files discovery fallback |
| `~/Library/Application Support` | `%LOCALAPPDATA%\PrismMCP` |
| macOS display placement policy | explicit no-op record in each step |

The completion contract survived unchanged because Prism writes the same terminal strings and a per-run `<script>.log` on Windows.

## 5. Archive compatibility work

Measured differences found by opening, saving and parsing real Windows documents:

1. Prism 11.2 upgrades `formatVersion` from `1-6-1` to **`1-6-2`**. The reader accepts both.
2. Windows adds **`maxWidth`** to observation replicate metadata. It is a display width, not a scientific field; the verifier now admits it while keeping every other unknown field fail-closed.
3. A two-table document contains ten datasets: two column-title text sets, two `y_single` value sets and one row-title text set per table. The existing type checks handled them.
4. The seed's `createdBy` remains macOS; `modifiedBy` becomes Windows `11.2.0.346`. The scientific objects and archive format are native.

## 6. Windows-specific behavior changes

- **Open documents are refused.** Prism locks an open archive and offers no dirty flag. The upstream "clean but open can be normalized" path is replaced by an explicit save/close requirement.
- **Close saves first.** A script `Close` silently discards unsaved edits; `prism_close_document` and the same-path save path now save the current native state before closing.
- **Scripts use the ANSI code page.** A UTF-8 BOM broke the first command (`CreateLog` became garbage and was rejected). UTF-8 without BOM still mojibaked Chinese titles. Writing in `locale.getpreferredencoding(False)` (`cp936`) fixed Chinese table names, column labels, graph titles and paths.
- **No UI-dialog tools.** The seven native-dialog tools are explicit stubs that raise `NATIVE_ADAPTER_UNAVAILABLE`; they never dispatch a partial operation.
- **Capabilities are honest.** The upstream macOS "verified native controls" blocks are replaced with Windows status, the `1-6-2` format, the ANSI note and the script dispatch description.

## 7. Verification mapping

| Reconstruction claim | Verification |
| --- | --- |
| Prism executes generated scripts on Windows | live `probe.pzc`, `CreateLog`/`OpenOutput`/`WText`; `<script>.log` terminal marker |
| Native document creation | two-table create: 2/2/2 objects + layout, exact observations |
| Native recalculation | analysis parameters changed, Prism reopened and recalculated, results re-read |
| Native layout and export | 1×3 layout; 9 PDF/SVG/PNG files with valid signatures |
| Save/close semantics preserve edits | open → save → close; archive re-read; window gone |
| Non-ASCII support | Chinese document path and titles created, inspected, opened, closed |
| MCP contract | stdio `tools/list` returns 27 tools; offline suite 10 passed |
| Error handling | invalid command → owned `ERROR! STOPPED!` dialog dismissed, no quarantine left |

Full dated record: [`VERIFICATION.md`](VERIFICATION.md).

## 8. What was deliberately not rebuilt

- Prism's statistics, curve fitting and graph renderer. Prism does that work; duplicating it would not be the same software.
- A native binary clone of `prism.exe`. The 108 MB MFC/WebView2 application with 50,000+ analyzed functions is not a realistic or useful clean-room target for this task.
- COM `Prism.Command` automation. Registration exists (`prism.exe /Automation`) but there is no TypeLib; `CoCreateInstance` returned `0x80080005` (`CO_E_SERVER_EXEC_FAILURE`) here, so the script file transport is the supported path.
- macOS Accessibility dialog flows, OCR label placement and marquee grouping.
- Color-scheme enumeration and pixel-level figure comparison.
