# REA evidence — GraphPad Prism 11.2 on Windows

Tool: `rea-agents` 7.0.0 (REA), run with a portable Node 24.23.0 because the installed Node 24.20.0 is below REA's supported floor. Registry access used `https://registry.npmmirror.com`.

## Commands and outcomes

| Command | Outcome |
| --- | --- |
| `rea inspect-pe-imports D:\Prism\prism.exe --json` | 49 imported libraries; first-party `BridgeCLR.dll` and `Core.dll`; OLE (`ole32`, `oledlg`, `oleacc`), ODBC, WebView2 loader, FreeImage delay-load, OpenSSL symbols present. |
| `rea inspect-pe-resources D:\Prism\prism.exe --json` | Full PE resource inventory for the 108,808,984-byte image. |
| `rea inspect-artifact D:\Prism\prism.exe --json` | Artifact inventory and bounded first observations. |
| `rea inspect-managed-artifact D:\Prism\UILib.dll --json` | Managed PE/CLI identity for `UILib` (WPF UI assembly). |
| `rea inspect-managed-members D:\Prism\UILib.dll --detail summary --evidence_output ... --json` | 223 deferred member inventory with complete source Evidence retained. |
| `rea inspect-desktop-application D:\Prism --detail summary --evidence_output ... --json` | Runtime candidates from bounded directory and header observations. |

## Findings that shaped the port

1. `prism.exe` is a native PE32+ x64 MFC executable, not a .NET app. The managed UI lives in `UILib.dll`; `BridgeCLR.dll` is C++/CLI mixed mode; `Core.dll` is native.
2. Windows-native control providers in REA cover filesystem/DACL/Job-Object only. `observe_native_ui` and `capture_native_ui_scenario` are macOS/Accessibility; desktop capture/state is Linux/X11. The port therefore uses Win32 window enumeration and Prism's script controller instead of UIA tree automation.
3. Registry inspection (outside REA) established the executable automation surface: `.pzc` is associated with `Prism.Script`, `Prism.Command` has a `LocalServer` of `prism.exe /Automation` but no TypeLib, and `Prism.Document` is an OLE document server. The supported transport is the script file, not COM.
4. The installed `ScriptHelper.rtf` and the UTF-16LE strings in `prism.exe` supplied the command vocabulary and terminal evidence used by the runtime.

## Files

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `prism-pe-imports.json` | 729,694 | `57a9a30ab43fcc0c0e49fd895196b8e46d7513b0beca7644c84a59dda275ddcf` |
| `prism-pe-resources.json` | 4,494,914 | `878d2a0c2048efef00e89b0bdd4b6cefc882c7a18075cafff7580481bc3d4b61` |
| `prism-inspect-artifact.json` | 19,120 | `0b5812bd5a28516f44141d47ddd59c5cfad92e2e90ce51b16186b19e2cb62133` |
| `uilib-managed-artifact.json` | 13,050 | `bc2713368ac5c0680d93293c4c4792b68b3538e23770f28347fd272c26154ecf` |
| `uilib-managed-members.json` | 14,368 | `f17d56d7a34b8b1bf021481698e94ceae62bafa3112b9974ce76d076c1eaf11d` |
| `uilib-members-evidence.json` | 9,120,942 | `5e50b708d63a58c03cb349a4b678fa8f736db30cee1498f44b32a87cc53f2b9a` |
| `install-desktop-application.json` | 10,648 | `457bc8a56292fd49855fa276ad7f39873bb914245950198eeb6687516b8a8735` |
| `install-evidence.json` | 170,518 | `d63f0261913c88dd758f7e4fd45af2f2887563bbe2db59b8cdb40b779f61f87e` |

Complete manifest: [`../evidence/MANIFEST.json`](../evidence/MANIFEST.json).

## Limitations

REA is static here: no Ghidra/IDA/Hopper provider was configured, so no decompilation was attempted. Results are identity, import/resource inventory, managed metadata and bounded observations. Run `rea doctor` to see provider state on another machine.
