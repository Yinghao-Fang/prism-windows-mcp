# Craft Anything evidence — deep-mode analysis

Tool: **Craft Anything 0.6.1**, Windows x64 portable (`craft-anything-cli.exe`), downloaded from the v0.6.1 release through a GitHub proxy. Archive SHA-256: `bd370fbaa2b44dbc13581db5ffd2bf66924ed40e433c7902212aa17ca781de54` (69,934,191 bytes, as published on the project's site).

Project: `D:\cany\prism.cany` (deep mode; builtin engines only — no Ghidra, JADX, Frida, GDB or LLDB installed).

## Commands

```powershell
craft-anything-cli.exe --project D:\cany\prism.cany --deep --format md triage D:\Prism\prism.exe
craft-anything-cli.exe --project D:\cany\prism.cany --deep --format md core_overview_show D:\Prism\prism.exe
craft-anything-cli.exe --project D:\cany\prism.cany --deep --format md managed_assembly_show D:\Prism\UILib.dll
craft-anything-cli.exe --project D:\cany\prism.cany --deep --format md report --out ...\prism-report.md
```

## Findings

### `prism.exe` (native PE)

| Fact | Value |
| --- | --- |
| Format / architecture | PE (Windows), x86_64 |
| Entry point | `0x140038ae1` |
| Symbols | stripped; generated names |
| Libraries | 49 |
| Functions discovered | 50,000 (analysis cap; list incomplete) |
| Instructions | 3,663,775 |
| Basic blocks | 614,677 |
| Cross-references | 728,004 |
| Strings | 200,397 (200,000 cap) |
| Imports | 2,385 |
| Unresolved indirect jumps | 1,977 |
| Toolchain hint | markers only; no packer conclusion |

The overview explicitly records that function discovery stopped at the cap and that absence of a function is not proof. That is enough to reject a "rewrite prism.exe" strategy and target the feature boundary instead.

### `UILib.dll` (managed UI)

| Fact | Value |
| --- | --- |
| Assembly | `UILib`, version 1.0.0.0 |
| Kind | library, dotnet-framework, IL-only, AnyCPU |
| Types / methods | 223 / 1,721 |
| References | 11 assembly references, 4 module references |
| Target | .NET Framework 4.8 |
| Limits | read from file only; no reflection or runtime-generated code |

This confirms the split: the host is native MFC, the managed island is WPF UI, and the automation surface is the host's script engine.

## Files

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `prism-triage.md` | 5,092 | `76480fef91271b19a98833e11021a6da81b300224bfab2cd097e902805504ac9` |
| `prism-overview.md` | 11,160 | `63ceb55cbebf274e72969acceb36a44044b2d097e5ed41c47ed3f994a1aba1f8` |
| `uilib-assembly.md` | 18,690 | `d92acb6907d98996cf995e77d626aef5b8b716c5115269c6c7c82b1f3b60041e` |
| `prism-report.md` | 1,110 | `06fc7088c012481fb8d680c63d2d5551cc2129465cc426eb41bcbc9415c43d65` |

Complete manifest: [`../evidence/MANIFEST.json`](../evidence/MANIFEST.json).

## How this fed the reconstruction

- Confirmed native host + managed UI rather than an all-.NET application.
- Established the size ceiling and the absence of local symbols, so reconstruction stayed at the MCP feature boundary (native Prism executes the science).
- Confirmed that no decompiler or tracing engine was available; the script surface discovered from the install itself became the transport.
- The generated investigation report gives a reproducible starting point if a later pass adds Ghidra for deeper native study.
