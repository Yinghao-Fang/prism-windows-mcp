# Craft Anything × GraphPad Prism 11.2 — Windows playbook

Written 2026-12-01 on the target machine (`AMD64`, Windows 11 家庭版 中文版 10.0.26300, 16 cores, 15.6 GB RAM).
Every claim marked **[verified]** was read from source or measured on this box in this session; **[estimate]** is a
projection, **[unverified]** is a plan not yet run here.

> **Verdict:** run the **prebuilt portable ZIP** (v0.6.1). It ships both `craft-anything.exe` and
> `craft-anything-cli.exe`, is a strict subset of the local 0.7.0 tool inventory (8 tools newer, none needed for
> Prism), needs zero toolchain, and goes from download to first evidence in ~3 minutes. Build from source only for
> the 8 extra tools or to patch the engine — budget ~30-50 min and 10-15 GB, plus an MSVC toolchain that is not on
> this machine.

---

## 0. Contents

1. Machine state (measured)
2. What Craft Anything is, and its four entry points
3. Prebuilt Windows binaries — exact URLs, contents, checksums
4. Build from source — install, command, time, disk, pitfalls
5. Prism 11.2 target map — the five surfaces and the tools for each
6. Exact CLI recipes for the Prism engagement
7. Wiring a coding agent (MCP): Claude Code, Codex, Cursor, generic
8. The clean-room rebuild workflow (`rebuild`, `rebuild_*`, app checks)
9. Where evidence, settings and projects live
10. Known gaps and how to work around them
11. Runbook: first session, start to finish
12. Appendix A — verified vs unverified · Appendix B — source references

---

## 1. Machine state (measured 2026-12-01)

| Item | Value | Notes |
|---|---|---|
| CPU / RAM | 16 cores / 15.6 GB | enough for a parallel release build |
| OS | Windows 11 家庭版 中文版, 10.0.26300 | GUI + UI Automation available |
| Free disk | C: 19.7 GB · D: 25.9 GB · E: 25.5 GB | **tight**; source builds must put `target/` off C: |
| `cargo` / `rustc` / `rustup` | **absent** | no Rust at all |
| `vswhere.exe`, VS 2022, Windows Kits | **absent** | no MSVC, no Windows SDK, no `rc.exe` |
| `git` | **absent** | not required: Cargo fetches git deps with its built-in client |
| `dotnet` | **absent** | blocks `ilspycmd` (the only C# source decompiler route) |
| node 24 / python 3.12 / uv / winget | present | winget is the install path for §4 |
| `claude` CLI | present | usable as the `rebuild` builder backend |
| Reachability | `index.crates.io`, `static.crates.io`, `static.rust-lang.org`, `github.com`, `codeload.github.com`, `api.github.com` all HTTP 200 | **network is not the blocker** |
| Prism | **installed**: `D:\Prism\prism.exe`, GraphPad Prism 11.2.0.346, install root `D:\Prism\` | 328 files, 171 MB |

---

## 2. What Craft Anything is, and its four entry points

One Rust engine, four front ends, 320 advertised tools (303 tools in the 0.6.1 binary, 311 in the local 0.7.0
source). Every tool is simultaneously an MCP tool, a CLI subcommand (`craft-anything-cli <id with dashes>`) and a
button in the desktop app; the app's panels are required by `AGENTS.md` to go through the same registered commands.

| Entry point | Binary | Use for the Prism job |
|---|---|---|
| CLI | `craft-anything-cli.exe` | scripted recon, one tool per command, JSON out — the main surface here |
| MCP server | `craft-anything-cli.exe mcp` | the agent-driven loop (Claude Code / Codex / Cursor), state kept across calls |
| Desktop app | `craft-anything.exe` | the workbench UI (functions, pseudo-C, hex, call graph, evidence ledger) for manual browsing |
| Web viewer | `craft-anything-web-<ver>.zip` | browser-only "what is this file" viewer; not needed |

`Cargo.toml` facts that shape everything: workspace version **0.7.0**, `edition = "2024"`, `rust-version = 1.97`,
`unsafe_code = "forbid"`, and three `[patch.crates-io]` entries pointing at `vendor/wgpu-hal`, `vendor/winit`,
`vendor/egui-wgpu`. Those patches only matter for the egui desktop app — **the CLI does not depend on
`craft-anything-ui-egui`**, so a CLI-only build never compiles wgpu/winit/eframe.

Exit codes: `0` success, `1` operation failed (structured error printed to stdout as JSON), `2` usage error,
`130` interrupted.

---

## 3. Prebuilt Windows binaries — this is the recommendation

Latest published release: **v0.6.1** (tag `v0.6.1`, target commit `48a9c5a60ff83ff620f98661339be6281a7debc6`,
published 2026-11-12). There is no 0.7.0 release yet; the local checkout is ahead of the newest binary.

### 3.1 Download

```powershell
# portable ZIP — contains BOTH executables (verified by reading the ZIP central directory over HTTP range)
$zip = "$env:TEMP\cany-0.6.1.zip"
curl.exe -L --fail -o $zip `
  https://github.com/storytold/craft-anything/releases/download/v0.6.1/craft-anything-0.6.1-windows-x64-portable.zip
```

| Asset | Filename | Bytes | sha256 |
|---|---|---|---|
| Portable x64 (use this) | `craft-anything-0.6.1-windows-x64-portable.zip` | 69,934,191 | `bd370fbaa2b44dbc13581db5ffd2bf66924ed40e433c7902212aa17ca781de54` |
| MSI x64 | `craft-anything-0.6.1-windows-x64.msi` | 58,265,600 | `e0d4daf96d657f98efda7348b20d399b183f2411cde00aea0116a685e6af2cdd` |
| ARM64 portable | `craft-anything-0.6.1-windows-arm64-portable.zip` | — | listed in `SHA256SUMS.txt` |
| Checksums | `SHA256SUMS.txt` (+ `.asc`, `release-signing-key.asc`) | 5,264 | `f833b4b89a9f05e59060796cde8db5a7bb5b95bbcad50f1d0e9cbde0e1531cc9` |

Base URL for every asset: `https://github.com/storytold/craft-anything/releases/download/v0.6.1/`
Landing pages that carry the same links: <https://getartcraft.com/apps/craft-anything> and
<https://github.com/storytold/craft-anything/releases>. `getartcraft.com` itself is a launcher/landing page — the
direct download it offers is the ArtCraft Launcher, which then installs Craft Anything; the ZIP above skips that.

### 3.2 What is inside (verified)

The `.exe` names were read out of the ZIP's central directory with an HTTP `Range` request (206, 400,000 tail bytes)
without downloading the whole file:

```
craft-anything-0.6.1-windows-x64-portable/craft-anything.exe
craft-anything-0.6.1-windows-x64-portable/craft-anything-cli.exe
craft-anything-0.6.1-windows-x64-portable/portable.txt
craft-anything-0.6.1-windows-x64-portable/README.md
craft-anything-0.6.1-windows-x64-portable/OFL-*.txt   (bundled font licences)
```

Two consequences:

- **The CLI is in the portable ZIP.** `packaging/windows/package.ps1` documents this contract
  (`craft-anything.exe (+ craft-anything-cli.exe)`), and arm64 MSI/portable builds ship it too.
- **`portable.txt` flips the data directory**: settings, logs and the engine store go to
  `CraftAnythingData\` next to the exe instead of `%APPDATA%\craft-anything`. Delete that file if you want the
  normal roaming profile, or keep it to make the install self-contained (recommended on this box: the whole thing
  lives on D: and is trivially removable).

Both binaries are built with `-C target-feature=+crt-static`: no VC++ redistributable needed. The MSI and the exes
are code-signed upstream (signature verification not run here — no network-trust check performed in this session).

### 3.3 What 0.6.1 lacks vs the 0.7.0 source (verified diff of `docs/tools.md`)

303 tools vs 311; 0.6.1 is a strict subset. Missing from the binary: `build_files_search`,
`core_evidence_groups_list`, `engines_analysis_stop`, `game_unreal_sound_export`, `plugins_test`,
`project_usage_reset`, `web_site_sign_in`, `web_site_sign_out`. **None of these matter for Prism** (no website, no
Unreal, no plugin authoring). Nothing about managed/.NET, native PE, archive, runtime UI, evidence or rebuild
changed.

### 3.4 Nightly channel — do not use for this

`packaging/windows/nightly.ps1` builds a **GUI-only** archive and actively refuses a CLI:

```powershell
if ('craft-anything.exe' -notin $Names -or 'craft-anything-cli.exe' -in $Names -or 'portable.txt' -in $Names) {
  throw 'nightly ZIP payload violates the GUI-only profile contract'
}
```

Nightly artifacts are named `craft-anything-<ver>-windows-x86_64-nightly.zip` with a `nightly-v1` version identity
and are published only when the nightly workflow runs. For an agent-driven Prism job you want the CLI — take the
stable portable ZIP.

### 3.5 Install and verify

```powershell
$dst = 'D:\tools\cany'
New-Item -ItemType Directory -Force $dst | Out-Null
Expand-Archive $zip -DestinationPath $dst -Force
# flatten: the zip has one top folder
Get-ChildItem "$dst\craft-anything-0.6.1-windows-x64-portable\*" | Move-Item -Destination $dst -Force
Remove-Item "$dst\craft-anything-0.6.1-windows-x64-portable" -Recurse -Force

# integrity + smoke test
(Get-FileHash $zip -Algorithm SHA256).Hash   # must equal bd370fba…de54
& "$dst\craft-anything-cli.exe" --version    # expect: craft-anything-cli 0.6.1
& "$dst\craft-anything-cli.exe" capabilities # 303 tools, host triple x86_64-pc-windows-msvc
```

`--version` prints and exits; `capabilities` emits `{version, analysis_mode, tools, toolsets[], engines[], host}` and
is the fastest way to see which modes and engines this build actually has.

---

## 4. Build from source (only if you need the 8 tools or engine edits)

### 4.1 What has to be installed

| Step | Command | Install size | Time |
|---|---|---|---|
| MSVC Build Tools + Windows SDK | see below | ~3-5 GB | 10-20 min [estimate] |
| Rust (stable, ≥ 1.97) | `winget install --id Rustlang.Rustup` | ~1.2-1.5 GB | 3-5 min |
| git (optional) | `winget install --id Git.Git` | ~60 MB | <1 min |
| Cargo target dir | — | 4-8 GB [estimate] | — |

All three winget ids resolve on this machine (`winget show --exact` returned versions 17.14.45 / 1.29.3 / 2.56.1):

```powershell
winget install --id Microsoft.VisualStudio.2022.BuildTools --exact `
  --accept-package-agreements --accept-source-agreements `
  --override "--quiet --wait --norestart --nocache --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"

winget install --id Rustlang.Rustup --exact --accept-package-agreements --accept-source-agreements
winget install --id Git.Git --exact --accept-package-agreements --accept-source-agreements   # optional
```

`Microsoft.VisualStudio.Workload.VCTools --includeRecommended` pulls MSVC v143 (x64/x86) **and** the Windows 11 SDK,
which supplies `link.exe` and `rc.exe`. Open a **new** shell afterwards so `%USERPROFILE%\.cargo\bin` and the MSVC
paths are present. Rust stable on 2026-11-27 is **1.100.1**, comfortably above the workspace's `rust-version = 1.97`
— no nightly, no beta.

### 4.2 The build command

Only the CLI — this is the 3-5× faster path because it never touches wgpu/egui/winit:

```powershell
cd 'D:\skill大全\MCP\craft-anything'
$env:CARGO_TARGET_DIR = 'D:\cany-target'          # keep 4-8 GB off the 19 GB C: drive
cmd /c '"C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 &&^
        cargo build --release --locked -p craft-anything-cli'
```

Result: `D:\cany-target\release\craft-anything-cli.exe` (+ `.pdb`). Copy it next to the portable install, or
`cargo install --path apps/craft-anything-cli --locked` (same thing, into `~/.cargo/bin`).

Then:

```powershell
& 'D:\cany-target\release\craft-anything-cli.exe' --version
& 'D:\cany-target\release\craft-anything-cli.exe' doctor       # install, registrations, engines, MCP self-test
```

### 4.3 Pitfalls, ranked by how likely they are to bite

| # | Pitfall | Why | Fix |
|---|---|---|---|
| 1 | **`link.exe` not found** | rustup does not add MSVC to PATH; a plain PowerShell/cmd build fails at link time | run inside `VsDevCmd.bat -arch=x64` (as above) or the "x64 Native Tools Command Prompt for VS 2022" |
| 2 | **Tight C: drive** | MSVC ~4 GB + rustup ~1.4 GB + target 4-8 GB vs 19.7 GB free | `CARGO_TARGET_DIR=D:\cany-target`; optionally install VS to D: |
| 3 | **Non-ASCII paths** | repo lives at `D:\skill大全\MCP\...`; `rc.exe`/`link.exe` and some build scripts mishandle wide/CJK paths, and MAX_PATH bites under `target\release\build\*` | keep `CARGO_TARGET_DIR` ASCII (`D:\cany-target`); or `mklink /J D:\src\craft-anything "D:\skill大全\MCP\craft-anything"` and build through the junction |
| 4 | **`cargo build` with no `-p`** | default members include the GUI app and would compile the three vendored patched crates | always pass `-p craft-anything-cli` |
| 5 | **`--locked` fails** | 0.7.0 dev `Cargo.lock` may not match a locally edited tree | drop `--locked`; if it still resolves differently you are on a dirty tree |
| 6 | **git deps** | ~20 `craft-libs` crates are pinned to rev `cdee9b8…` (and `craft-nightly` to `1f6c3a2…`) on GitHub; Cargo fetches them with its own git client, no `git.exe` needed | GitHub is reachable now (verified). If it is blocked later, the source build is dead — use the binary |
| 7 | **`rc.exe` missing** | `apps/craft-anything-cli/build.rs` uses `winresource` for the DPI-aware manifest; on failure it prints a **warning** and continues | do not set `CRAFT_ANYTHING_REQUIRE_WINRES=1` locally (that turns it into an error; the release workflow uses it) |
| 8 | **Defender** | real-time scan of thousands of `.rlib`/`.o` files roughly doubles build time | add `D:\cany-target` and `%USERPROFILE%\.cargo` to exclusions |
| 9 | **Build script tries to fetch engines** | nothing at build time does; `engines_install` is a runtime tool | ignore |
| 10 | **Nightly env vars** | `CRAFT_ANYTHING_BUILD_CHANNEL=nightly-v1` demands a matching `CRAFT_ANYTHING_VERSION` and exits 1 otherwise | leave it unset (stable) or set `stable` |

**Time budget [estimate]:** crate fetch 3-8 min, cold release compile 10-25 min on 16 cores, incremental
`-p cli` rebuild 1-3 min. Full desktop app (`-p craft-anything`) adds wgpu/egui: +10-20 min and several GB.

### 4.4 Why not build the desktop app

`vendor/wgpu-hal`, `vendor/winit`, `vendor/egui-wgpu` are patched forks with their own notes
(`vendor/*/CRAFT_ANYTHING.md`). `docs/STATUS.md` records real Windows renderer pain: DX12 → WARP → Vulkan → OpenGL
fallback, and WARP texture filtering ~10× slower. All of that is GUI-only. For a Prism engagement the CLI + MCP
surface is complete: **every engine tool is reachable from the CLI**, and the only app-only things are pixels.

---

## 5. Prism 11.2 target map — five surfaces, and what hits each

Measured layout of `D:\Prism` (328 files, 171 MB):

| Surface | Evidence found here | Craft Anything toolset |
|---|---|---|
| **Native host** `prism.exe` — 103.77 MB, PE32+ x64, subsystem 2 (GUI), **CLR data directory RVA 0x0** → not a .NET assembly, native C++/MFC with a CLR bridge | functions, strings, imports, resources, embedded licence/version info | `native` (55 tools), `formats` |
| **.NET side**: `BridgeCLR.dll` (5.5 MB), `Core.dll` (0.3 MB), `UILib.dll` (0.31 MB), `Microsoft.Web.WebView2.Wpf.dll` (WPF is in the stack) + `en-US/UILib.resources.dll` | assembly identity, target framework, types/methods, IL, native-call boundaries | `managed` (8 tools) |
| **Document formats**: `.pzt` (49 samples) is **plain XML** (`<?xml version="1`); `.pzfx` (8) is Prism XML data; `.prismt` (11) templates; `.prism` is a **`Prism.DocumentBundle`** (`HKCR\.prism` → `"D:\Prism\prism.exe" "%1"`); `PrismXMLSchema.xml` + `PrismXMLStyleSheet.xml` ship the XML schema ("XML Schema for storing data and info tables from GraphPad Prism 9.0", © 1992-2026) | format inventory, XML surface, container sniffing | `core` (`core_archive_show`, `core_packed_files_list`, `core_text_read`), `formats` |
| **GUI automation flows**: menus, dialogs, New/Open/analysis pickers, analysis dialogs, results sheets | UI tree per window, scripted press/expand/toggle walks, window pictures | `runtime` (`runtime_ui_read`, `runtime_ui_walkthrough_record`, `native_window_capture`, `runtime_walkthrough_record`) |
| **Behaviour/state**: `Portfolio\`, `SampleData\`, `Equations\`, `Learn\`, `isul\`, `SampleScripts\` | scripts, sample documents, equation assets to replay | `core_text_read`, `core_archive_show`, `db_sqlite_show` if any SQLite appears |

Two modes gate all of this:

- **Clean room (default)** allows *only* the ids in `crates/engine/src/clean_room.rs` — session/evidence, the
  rebuilding workflow, `native_window_capture`, `runtime_ui_read`, `runtime_ui_walkthrough_record`,
  `runtime_walkthrough_record`, and website-as-a-visitor tools. **`core_target_open` itself is refused**, so every
  "look inside" path dies at the first call.
- **Deep** (`--deep`, `settings_set deep_mode true`, or the title-bar switch) unlocks the native, managed, formats,
  application and evidence tools.

**For reverse-engineering Prism you are in Deep mode from the first command.** The refusal is explicit and says so:
`FeatureMissing` + `"This looks inside the original (its code, files or page source), which Clean room never
does."` + remediation “Turn on Deep mode … `--deep` on the CLI.”

Also note **consent**: anything that launches a process or runs the target goes through `Effects`. From the CLI,
`main.rs` passes `Consent::Granted` only when `--allow-run` is present, otherwise `NotAsked` — so window capture and
walker tools need `--allow-run` on the CLI, and the MCP client's own approval flow otherwise
(`core_action_approve`).

### 5.1 Tools most relevant to this job (from `docs/tools.md`, 0.6.1 inventory)

| Goal | Tool ids (CLI subcommand = id with dashes) |
|---|---|
| First look at a file/app/folder | `core_target_triage`, `core_overview_show`, `app_folder_explain` |
| Open + identity | `core_target_open`, `core_targets_list`, `core_session_show` |
| Native PE | `native_sections_list`, `native_functions_list`, `native_functions_search`, `native_strings_browse`, `native_strings_find`, `native_xrefs_list`, `native_function_pseudocode`, `native_function_disassemble`, `native_call_graph_show`, `native_api_show`, `native_value_flow_show`, `native_pe_resources_list`, `native_publisher_show`, `native_library_calls_list`, `native_offered_symbols_list`, `native_pe_resources_list` |
| Feature-level trace (the useful unit) | `native_function_study` (function dossier), `core_feature_find` (trace a feature), `app_feature_follow`, `app_call_path_find`, `native_call_path_find` |
| .NET | `managed_assembly_show`, `managed_members_list`, `managed_native_calls_list`, `managed_app_graph_build`, `managed_assemblies_compare`, `managed_reconstruction_check`, `managed_ilspy_decompile` |
| Documents/archives | `core_archive_show`, `core_packed_files_list`, `core_packed_files_unpack`, `core_text_read`, `db_sqlite_show` |
| GUI reading/driving | `runtime_ui_read`, `runtime_ui_walkthrough_record`, `native_window_capture`, `runtime_walkthrough_record`, `runtime_captures_compare` |
| Evidence + narrative | `core_brief_write`, `core_plan_update`, `core_hypothesis_record`, `core_finding_record`, `core_unknown_add`, `core_handoff_write`, `core_evidence_show`, `core_evidence_browse`, `core_evidence_export`, `core_report_write` |
| Rebuild accounting | `app_source_import`, `app_ledger_build`, `app_coverage_evaluate`, `app_rebuild_claim_check`, `app_graphs_compare` |

**Flag discipline:** the CLI derives `--flags` from each tool's JSON schema
(`apps/craft-anything-cli/src/tool_args.rs`). `--flag value`, `--flag=value`, repeated arrays,
`--json '{...}'`, `@params.json`, or `-` (stdin) all work; booleans need no value. Only the flags used in §6 are
verified in source — for anything else run `craft-anything-cli <tool> --help`, which prints the schema-derived
options plus the target-open options.

---

## 6. Exact CLI recipes for the Prism engagement

Conventions used below:

- `$CLI = 'D:\tools\cany\craft-anything-cli.exe'`
- global flags go **before** the tool name: `--deep` (needed), `--allow-run` (process launch + consent),
  `--project <folder>` (keeps the evidence ledger between commands — **without it each command is its own session
  and accumulates nothing**), `--output-format json|jsonl|md|text|csv|tsv`.
- a tool whose spec `requires: Target` takes the **target path as first positional** and internally does
  `core_target_open` → tool → `core_target_close` for that one command.

```powershell
$CLI = 'D:\tools\cany\craft-anything-cli.exe'
$P   = 'D:\re\cany\prism11.cany'      # --project creates this folder + project.toml
$EXE = 'D:\Prism\prism.exe'
New-Item -ItemType Directory -Force (Split-Path $P) | Out-Null
```

### 6.1 Session, identity, first look

```powershell
& $CLI --deep --project $P triage $EXE                      # open + core_target_triage in one shot
& $CLI --deep --project $P core-target-open $EXE            # -> {id, kind, sha256, size, ...}
& $CLI --deep --project $P core-session-show                # mode, active target, evidence count
& $CLI --deep --project $P core-targets-list
& $CLI --deep --project $P app-folder-explain 'D:\Prism'    # "what is this install built on"
& $CLI --deep --project $P native-publisher-show $EXE       # Authenticode signer, hashes
& $CLI --deep --project $P native-sections-list $EXE
& $CLI --deep --project $P native-pe-resources-list $EXE    # version info, icons, dialogs, licence strings
```

### 6.2 Native code: prism.exe

```powershell
& $CLI --deep --project $P native-functions-list $EXE --output-format jsonl > D:\re\prism-functions.jsonl
& $CLI --deep --project $P native-functions-search $EXE --json '{"query":"GraphPad"}'
& $CLI --deep --project $P native-strings-find $EXE --json '{"pattern":"Prism"}'
& $CLI --deep --project $P native-api-show $EXE                     # API boundary: imports/exports surfaced
& $CLI --deep --project $P native-function-study $EXE --json '{"function":"0x140001000"}'   # dossier
& $CLI --deep --project $P native-function-pseudocode $EXE --json '{"function":"0x140001000"}'
& $CLI --deep --project $P native-call-graph-show $EXE --json '{"function":"0x140001000"}'
& $CLI --deep --project $P core-feature-find $EXE --json '{"feature":"survival analysis"}'
```

Addresses/limits: `native-functions-list` and friends accept optional paging/limit keys — check
`--help` once; a 103 MB native image will be tens of thousands of functions, so prefer the summary-first evidence
(`core_evidence_browse`) over dumping everything into the terminal.

### 6.3 .NET assemblies

```powershell
$ASM = 'D:\Prism\BridgeCLR.dll'
& $CLI --deep --project $P managed-assembly-show 'D:\Prism\Core.dll'
& $CLI --deep --project $P managed-assembly-show --path $ASM
& $CLI --deep --project $P managed-members-list --json '{"path":"D:\\Prism\\Core.dll","limit":200}'
& $CLI --deep --project $P managed-members-list --json '{"path":"D:\\Prism\\BridgeCLR.dll","include_il":true,"max_instructions":40}'
& $CLI --deep --project $P managed-native-calls-list --json '{"path":"D:\\Prism\\BridgeCLR.dll"}'
& $CLI --deep --project $P managed-app-graph-build --json '{"path":"D:\\Prism\\BridgeCLR.dll"}'
```

Verified parameter names for this toolset (`crates/engine/src/tools/managed_tools.rs`):
`managed_members_list`: `path`, `type_names[]`, `offset`, `limit`, `include_il`, `max_instructions`;
`managed_assemblies_compare`: `left`, `right`, `max_rows`; `managed_app_graph_build`: `input`, `max_nodes`.

**C# source is not built in.** `docs/tool-status.md` is explicit: managed = “no C# decompiler (IL + structure
only)”. `managed_ilspy_decompile` shells out to an `ilspycmd` that you install yourself (`dotnet tool install -g
ilspycmd`), and `dotnet` is **absent** on this box — so plan on IL + structure, or install .NET SDK 10 and
`ilspycmd` as a separate step. `managed_reconstruction_check` then validates a re-written C# surface against the
original assembly.

### 6.4 Documents: `.prism`, `.pzt`, `.pzfx`, `PrismXMLSchema.xml`

```powershell
& $CLI --deep --project $P core-text-read 'D:\Prism\PrismXMLSchema.xml'
& $CLI --deep --project $P core-text-read 'D:\Prism\Portfolio\Graphs to explore\Area fills.pzt'
& $CLI --deep --project $P core-archive-show 'D:\path\to\sample.prism'          # ZIP/bundle inventory if zipped
& $CLI --deep --project $P core-packed-files-list 'D:\path\to\sample.prism'
& $CLI --deep --project $P core-packed-files-unpack 'D:\path\to\sample.prism'
& $CLI --deep --project $P db-sqlite-show 'D:\path\to\anything.sqlite'
```

`core_text_read` params: `path`, `offset`, `limit` (1-2000 lines). Container sniffing is content-based, so
`core_archive_show` is the right first call on any unknown `.prism`; the `.pzt` files in `D:\Prism\Portfolio` are
plain XML and read directly.

### 6.5 GUI: read and drive Prism

Two paths, and you must know which one you are on:

```powershell
# (a) one-shot: launch, wait, picture the window, dump the UI tree, close.
#     Consent + process launch -> --allow-run. Windows + macOS only.
& $CLI --deep --allow-run --project $P native-window-capture `
    --program $EXE --wait-secs 20 `
    --output D:\re\shots\prism-main.png `
    --ui-tree D:\re\shots\prism-main-ui.json

# (b) live app: start Prism yourself, then read/drive by pid (UI Automation).
Start-Process 'D:\Prism\prism.exe'
$pid2 = (Get-Process prism | Select-Object -First 1).Id
& $CLI --deep --allow-run --project $P runtime-ui-read --pid $pid2 --max-nodes 5000
& $CLI --deep --allow-run --project $P runtime-ui-walkthrough-record --pid $pid2 `
    --steps '[{"action":"press","element":"File"},{"action":"press","element":"New project"}]' `
    --duration-ms 15000
```

Verified parameter names: `native_window_capture`: `program`, `args[]`, `working_directory`, `wait_secs` (1-120),
`output`, `ui_tree`; `runtime_ui_read`: `pid`, `window_id`, `screenshot`, `accessibility`, `max_nodes`;
`runtime_ui_walkthrough_record`: `pid`, `steps[]` (`{action, element}`), `max_nodes`, `duration_ms`.

**Hard limit to design around:** on Windows the walker supports *press, expand, collapse, toggle, select, focus*
(plus `AXPress`/`AXShowMenu`/`AXRaise`). **There is no “type text” action** and password fields are never read. So
Craft Anything can *read and click* Prism's menus/dialogs, but cannot type into a data table or a dialog field. For
flows that need typing, write the clicks you can prove with the walker, and record the typed input as your own
evidence (`core_finding_record` with the script and a screenshot) — or use PowerShell `System.Windows.Automation` /
`SendKeys` yourself and cite the output as an attached finding. Do not claim the walker typed anything.

### 6.6 Run a console front end / scripted behaviour

```powershell
& $CLI --deep --allow-run --project $P runtime-walkthrough-record --json @run.json
```

`runtime_walkthrough_record` params (verified): `executable`, `arguments[]`, `working_directory`, `environment{}`,
`watched_paths[]` (path+size+sha256 before/after), `terminal{}`, `events[]` (`at_ms` timeline of typed input,
resizes, signals), `timeout_ms`, `idle_timeout_ms`, `settle_ms`, `finish_ms`, `limits{}`, `sandbox`, `normalization{}`.
This is a PTY tool for console programs — Prism itself is a GUI app, so use it for any Prism command-line helper
(`prismupdate.exe`, script runners), not for the GUI.

### 6.7 Record, export, report

```powershell
& $CLI --deep --project $P core-finding-record --json '{"summary":"...","evidence_ids":["ev_..."],"confidence":"high"}'
& $CLI --deep --project $P core-unknown-add --json '{"question":"...","what_would_settle":"..."}'
& $CLI --deep --project $P core-handoff-write --json '{"note":"where we are, what is next, traps"}'
& $CLI --deep --project $P core-evidence-export --path D:\re\prism-evidence.json
& $CLI --deep --project $P core-report-write --format markdown --out D:\re\prism-report.md
& $CLI --deep --project $P report $EXE --html --out D:\re\prism-report.html   # built-in shortcut
```

`core_evidence_export`: `path` (absolute), `overwrite`. `core_report_write`: `format` (`markdown`|`html`),
`include_evidence`, optional `path`. The `report` subcommand is a thin shortcut that opens the target first, so its
evidence is tied to that file's sha256.

**Session rule that bites:** each CLI invocation is a fresh process. Pass `--project` every time, or the ledger from
command 1 is gone by command 2. The MCP server (§7) holds one session for the whole conversation and does not have
this problem.

---

## 7. Wiring a coding agent (MCP)

### 7.1 The server

`craft-anything-cli mcp` — newline-delimited JSON-RPC 2.0 over **stdin/stdout** (`crates/mcp/src/lib.rs`),
server name `craft-anything`, protocol versions from `craft_mcp_server::SUPPORTED_VERSIONS`.

```
craft-anything-cli [GLOBAL] mcp [--all-tools] [--restricted] [--allow-web] [--allow-capture]
                               [--inbox DIR] [--target JSON]...
```

| Flag | Effect |
|---|---|
| `--all-tools` | list every tool at once instead of Essentials + enabled toolsets |
| `--restricted` | shared-host mode: hides host-acting tools, web/capture off unless allowed |
| `--allow-web` / `--allow-capture` | re-enable web tools in restricted mode |
| `--inbox DIR` | folder where the server posts questions/approvals for the desktop app to answer |
| `--target JSON` | restore desktop target metadata (repeatable, active last) |
| global `--deep` / `--clean-room` | the mode the MCP server runs in (Clean room is the default) |
| global `--allow-run` | every call treated as consented |
| global `--project DIR` | the `.cany` project whose ledger the server writes |

Environment equivalents: `CRAFT_ANYTHING_MCP_ALL_TOOLS=1`, `CRAFT_ANYTHING_MCP_RESTRICTED=1`,
`CRAFT_ANYTHING_MCP_ALLOW_WEB=1`, `CRAFT_ANYTHING_MCP_ALLOW_CAPTURE=1`,
`CRAFT_ANYTHING_MCP_MAX_RESPONSE_BYTES=<n>` (min 64 KiB), `CRAFT_ANYTHING_LOG=trace|debug|info|warn|error`,
`CRAFT_ANYTHING_CONFIG_DIR=<dir>`.

Note: `AGENTS.md` rule 18 describes future `--automation-read-root` / `--automation-write-root` flags. **They are
not in the 0.7.0 CLI** (`apps/craft-anything-cli/src/main.rs` has no such args) — pass `--project` instead or the
server exits with a usage error (code 2).

### 7.2 Progressive toolsets — the trap for this job

`tools/list` returns **only the Essentials toolset (36 tools)** plus two meta-tools. The native/managed/runtime
tools you need are *not listed* until the client asks:

- call `list_toolsets`, then `enable_toolset` with `native`, `managed`, `formats`, `runtime`, `application`,
  `build`, `projects`, or `all` (it then sends `notifications/tools/list_changed`), **or**
- start the server with `--all-tools` / `CRAFT_ANYTHING_MCP_ALL_TOOLS=1`.

A generic client with no dynamic tool-list support must use `--all-tools`. Claude Code and Codex both handle the
list-changed notification, but starting with `--all-tools` is one less failure mode.

### 7.3 Config file per client

**Claude Code** — user scope `%USERPROFILE%\.claude.json` (JSONC; `CLAUDE_CONFIG_DIR` overrides the folder);
project scope `.mcp.json` in the repo. Key path `mcpServers`:

```json
{
  "mcpServers": {
    "craft-anything": {
      "command": "D:\\tools\\cany\\craft-anything-cli.exe",
      "args": ["--deep", "--allow-run", "--project", "D:\\re\\cany\\prism11.cany", "mcp", "--all-tools"]
    }
  }
}
```

Claude Code exposes each tool as `mcp__craft-anything__<tool id>`, e.g.
`mcp__craft-anything__core_target_open`, `mcp__craft-anything__native_function_pseudocode`. That naming is what
`docs/claude-code.md` relies on (`--permission-prompt-tool mcp__craft-anything__core_action_approve`).

**Codex** — `%CODEX_HOME%\config.toml` (default `%USERPROFILE%\.codex\config.toml`), TOML, `[mcp_servers.<name>]`:

```toml
[mcp_servers.craft-anything]
command = "D:\\tools\\cany\\craft-anything-cli.exe"
args = ["--deep", "--allow-run", "--project", "D:\\re\\cany\\prism11.cany", "mcp", "--all-tools"]
```

**Cursor** — `%USERPROFILE%\.cursor\mcp.json`, `mcpServers` (same JSON shape as Claude Code).
**VS Code** — `%APPDATA%\Code\User\mcp.json`, key `servers`, entry needs `"type": "stdio"`.
**OpenCode** — `mcp` table with `{"type":"local","command":[...],"enabled":true}`.

**Generic MCP client** — spawn
`D:\tools\cany\craft-anything-cli.exe --deep --allow-run --project D:\re\cany\prism11.cany mcp --all-tools`,
speak JSON-RPC 2.0 line-delimited on its stdio, send `initialize` then `tools/list`.

The built-in path does all this for you:

```powershell
& $CLI setup --dry-run --client claude_code      # show the exact edit
& $CLI setup --client claude_code --yes          # apply (writes ~/.claude.json, backs it up)
& $CLI setup --all-detected --yes                # every client it finds
& $CLI doctor                                    # includes an MCP self-test that starts `mcp` and talks to it
```

`setup` registers `<path to craft-anything-cli> mcp`, installs the skill directory for clients that take one, and
backs up configs as `<file>.craft-anything.backup`. `uninstall` removes the registration and the skill.

### 7.4 What the agent gets beyond tools

- **Resources**: `evidence://<id>` (one evidence record as JSON) and `investigation://brief|plan|findings|
  hypotheses|handoff|state|journal`.
- **Prompts**: six guided prompts with argument completion (`prompts.rs`), including the study/rebuild flow.
- **Progress + cancel**: `_meta.progressToken` gets progress notifications; `notifications/cancelled` cancels.
- **Size budget**: 8 MiB per response line by default; **80 KiB automatically for Claude Code** (its
  `MAX_MCP_OUTPUT_TOKENS`), because each result is carried twice (text + `structuredContent`). Over budget, the
  server returns an `over_limit` error pointing at `evidence://<id>` — the agent then pages with
  `core_evidence_browse`. Do not fight this; ask for summaries first.
- **Consent**: tools that run code or change a device return `consent_required` unless started with `--allow-run`;
  the client's approval flow decides (in Claude Code, through `core_action_approve`).

### 7.5 Driving it from the CLI instead of MCP

Every MCP call is a CLI call. When the client misbehaves, script the tools directly (§6) and feed the JSON into the
agent as text. The MCP advantage is one long session (target stays open, ledger accumulates, `--inbox` questions);
the CLI advantage is that each step is reproducible in a shell and diffable.

---

## 8. The clean-room rebuild workflow

Two layers share the name “rebuild”:

1. **The workflow** `rebuild` starts a project: study → build → check → refine, driven by a coding agent
   (Claude Code here), with the project's evidence as the builder's brief.
2. **The tools** (`rebuild_start`, `rebuild_status`, `rebuild_check`, `rebuild_note`, `rebuild_question_ask`, …)
   which the desktop app and MCP clients use to run the same thing headless.

### 8.1 Command

```powershell
& $CLI --allow-run rebuild 'D:\Prism' "Recreate the core analysis workflow of this desktop app: data table in,
    choose an analysis, results sheet and a graph out" --rounds 2
& $CLI rebuild - "..." --build-with 'C# (.NET)'            # new project, no target
& $CLI rebuild 'D:\Prism' "make the results pane resizable" --continue-in 'D:\Craft Anything\prism-11-rebuild'
& $CLI rebuild 'D:\Prism' "..." --project-folder 'D:\re\prism-rebuild' --existing edit
& $CLI rebuild 'D:\Prism' "..." --unattended               # first choice for questions, approvals refused
& $CLI rebuild 'D:\Prism' "..." --backend 'Claude Code'    # pick a configured backend
& $CLI ai list                                             # what backends are configured (ai list|detect|add)
```

Flags (verified in `rebuild_cmd.rs`): `--projects-dir`, `--project-folder` (with `--existing edit|start-from`),
`--continue-in` (+ `--resume`), `--backend`, `--rounds` (default 2), `--unattended`, `--build-with`,
`--generate-assets`. `--build-with` and `--generate-assets` are new-project only.

Stacks available (`crates/ai/src/rebuild/stacks.toml`): `Builder's choice`, `C# (.NET)`, `Rust + egui (eframe)`,
`Rust (console)`, `Electron`, `React + TypeScript (Vite)`, `Next.js + TypeScript`, `Python`, `Go`, `Java`,
`Plain HTML and CSS`, `Phaser`, `Bevy`, `Unity`, `Unreal Engine`, `Godot` (+ `shadcn/ui`, `Tailwind CSS`). For a
Windows-oriented Prism rebuild the honest choices are **`C# (.NET)`** (WPF/WinForms parity, Windows-first) or
**`Rust + egui (eframe)`** (matches what Craft Anything's own app-default for an unrecognised app is:
`AppKind::default_stack` returns `Rust + egui (eframe)` unless the target is a console program in Deep mode).

### 8.2 Target kind and checks

`kinds/app.rs` — the fallback kind, which is what a desktop `.exe` gets:

- `detect` → `Some(1)` (whatever isn’t a website/game is an app).
- checks: `BuildCheck`, `RunsCheck`, `ScreenshotCheck`, `DeepOnly(MechanicsCheck)`.
- in Deep mode the brief also carries a “decompile first” note and the mechanics contract: the builder must keep an
  `app/mechanics.json` describing behaviour, and `MechanicsCheck` verifies it — that is the guard that stops a
  pretty-but-hollow clone.
- console programs (detected in Deep mode via `runs::is_console`) are compared by recorded runs instead of pictures.

So a Prism rebuild is judged on: it builds, it runs, its screenshots line up with `capture/`, and its mechanics
sheet matches the observed behaviour. Plan the rebuild around observable flows (open a table, run an analysis, see
a results sheet, get a graph), not around the whole product.

### 8.3 Honestness tools you should actually use

```powershell
& $CLI --deep --project $P app-source-import --path 'D:\re\prism-rebuild\app'
& $CLI --deep --project $P app-ledger-build --json @ledger.json      # application + manifest + reviewed_expectations
& $CLI --deep --project $P app-coverage-evaluate --json @ledger.json  # how complete is the rebuild
& $CLI --deep --project $P app-rebuild-claim-check --json @claim.json  # specification.goal + expectations.evidence_ids
& $CLI --deep --project $P app-graphs-compare --json @graphs.json
```

`app_rebuild_claim_check` takes a `specification` object (`goal`, `expectations[].evidence_ids` — verified from the
CLI's own help test) and refuses claims that cite evidence ids that don't exist. That is the mechanism that keeps a
clean-room rebuild from drifting into “trust me”.

### 8.4 Project layout the rebuild writes

Per `README.md` and `docs/file-formats.md`:

```
<project>/
  craft.json            request, target, status, history (MANIFEST_VERSION 7)
  capture/              what was recorded from the target (screenshots, runs, states)
  app/                  the generated project (editable in place with --existing edit)
    mechanics.json      behaviour sheet the builder must keep (Deep mode)
  checks/round-N/       each comparison against the original
    self-test.json      when the built game/app has --self-test
  investigation.cany/   evidence (project.toml + ledger)
  inbox/                questions, approvals, build-progress.json, queued-request.json, feed.lock
  feed.json             the run conversation (FEED_VERSION 6)
  transcript.json       API-builder conversation (not used with CLI agents)
  usage.json            token/round accounting
```

Default projects folder: `Documents\Craft Anything`; change it in Settings or pass `--projects-dir`.

---

## 9. Where evidence, settings and projects live

| Thing | Path on this box | Rule |
|---|---|---|
| Settings, logs, engine store | `%APPDATA%\craft-anything\` → `C:\Users\xiaofang\AppData\Roaming\craft-anything\` | `CRAFT_ANYTHING_CONFIG_DIR` overrides; `portable.txt` next to the exe redirects to `<exe dir>\CraftAnythingData` |
| Config file | `<config dir>\config.toml` | `SETTINGS_VERSION = 2`; newer files are loaded, never saved over |
| Logs | `<config dir>\logs\` | also `desktop.log`, `renderer` for the GUI; `CRAFT_ANYTHING_LOG` for CLI verbosity |
| CLI/MCP evidence | the `--project <dir>.cany` folder (`project.toml` + ledger) | **must be passed on every CLI call**; MCP holds it for the session |
| Evidence export | any absolute path you name | bundle header `{"format":"craft-anything-evidence-bundle","version":1,"records":[…],"unknowns":[…]}` |
| Rebuild projects | `<projects dir>\<name>\` (default `Documents\Craft Anything`) | see §8.4 |
| Portable install data | `<exe dir>\CraftAnythingData\` when `portable.txt` is present | recommended here: nothing lands on C: |

The portable ZIP ships `portable.txt`, so the recommendation in §3 keeps settings and logs inside `D:\tools\cany` —
one folder to delete when the job is done.

---

## 10. Known gaps, and the workaround for each

| Gap | Source | Workaround |
|---|---|---|
| No C# decompiler in-engine | `docs/tool-status.md`: managed = “no C# decompiler (IL + structure only)” | read IL/structure with `managed_*`; add `dotnet` + `ilspycmd` for `managed_ilspy_decompile`, or hand-write C# and validate with `managed_reconstruction_check` |
| Windows UI walker cannot type | `apple_runtime.rs` action list: press/expand/collapse/toggle/select/focus | design flows as click-and-observe; record typed input as your own evidence; or drive typing with PowerShell UIAutomation and cite it |
| Password field values are never read | same tool family | expected; treat credentials as out of scope for evidence |
| Clean room refuses `core_target_open` | `crates/engine/src/clean_room.rs` | `--deep` from the first command |
| GUI renderer pain on Windows (DX12/WARP/Vulkan fallback) | `docs/STATUS.md` “Windows renderer fallback” | irrelevant for the CLI; if the app misbehaves, `WGPU_BACKEND`/`CRAFT_ANYTHING_RENDERER` |
| `web_site_open` browser is per-session; CLI commands are separate sessions | `docs/tool-status.md` (#153) | irrelevant here (no website target); if needed, use MCP or `rebuild` |
| 0.6.1 binary is 8 tools behind source | §3.3 diff | none of the 8 touch this job; build from source only if you need them |
| `--automation-read-root` doesn't exist | `AGENTS.md` rule 18 vs `main.rs` | use `--project`/`--inbox` |
| MCP default list is Essentials-only | `crates/mcp/src/lib.rs` | `--all-tools` or `enable_toolset` |
| Frida / Ghidra / Rizin engines are optional and absent | `docs/tool-status.md`, `engines_list` | the built-in engine covers PE/.NET/XML without them; `engines_install` if you want Ghidra in Deep mode |

---

## 11. Runbook — first session, start to finish

| # | Step | Command | Expected | Time |
|---|---|---|---|---|
| 1 | Install CLI | §3.5 | `craft-anything-cli 0.6.1`, 303 tools | 3 min |
| 2 | Sanity | `capabilities`, `commands`, `doctor` | host triple, deep/clean-room, engines | 1 min |
| 3 | Project | `--deep --project D:\re\cany\prism11.cany triage D:\Prism\prism.exe` | kind + sha256 + first evidence | 1 min |
| 4 | Native map | `native-publisher-show`, `native-sections-list`, `native-pe-resources-list` | signer, sections, version/UI resources | 5 min |
| 5 | .NET map | `managed-assembly-show` on `Core.dll`, `BridgeCLR.dll`, `UILib.dll` | frameworks, types, dependencies | 5 min |
| 6 | Documents | `core-text-read` on `PrismXMLSchema.xml` + a `.pzt`; `core-archive-show` on a `.prism` | XML schema, table/element names, bundle layout | 15 min |
| 7 | GUI map | `native-window-capture --ui-tree`, then `runtime-ui-read --pid` | window tree, control names for the flows | 15 min |
| 8 | Feature trace | `core-feature-find`, `native-function-study`, `managed-members-list` | call chains + types behind one analysis | 1-2 h |
| 9 | Evidence | `core-finding-record` per settled answer; `core-evidence-export` | `prism-evidence.json` | continuous |
| 10 | Brief | `core-handoff-write` + `core-report-write --out` | Markdown/HTML report | 10 min |
| 11 | Agent | §7 config, or `setup --client claude_code --yes` | agent sees `mcp__craft-anything__*` | 5 min |
| 12 | Rebuild | `rebuild 'D:\Prism' "<goal>" --build-with 'C# (.NET)' --rounds 2` | project, capture/, app/, checks/ | 30-90 min |

Ordering rule that saves the most time: **documents and GUI before native code.** The `.prism` XML schema and the
window tree tell you which behaviours matter; the 103 MB native binary is where you go to explain one of them, not
to explore.

---

## Appendix A — verified in this session vs not

Verified by reading source, running commands, or HTTP:

- Machine inventory (no Rust/MSVC/SDK/git/dotnet; winget/node/python/uv/claude present; 16 cores, 15.6 GB).
- Disk free (C: 19.7 GB, D: 25.9 GB, E: 25.5 GB).
- Network reachability: crates.io index + static, rustup dist, GitHub repo/archive/codeload/API — all 200.
- `winget show --exact` for `Microsoft.VisualStudio.2022.BuildTools` (17.14.45), `Rustlang.Rustup` (1.29.3),
  `Git.Git` (2.56.1).
- Latest Rust stable **1.100.1** (2026-11-27) → satisfies `rust-version = 1.97`.
- Release v0.6.1 asset names, sizes and digests (GitHub API); portable ZIP contents via an HTTP `Range` read of the
  ZIP central directory (`craft-anything.exe`, `craft-anything-cli.exe`, `portable.txt`, README, OFL licences).
- Nightly ZIP is GUI-only by assertion in `packaging/windows/nightly.ps1`.
- CLI surface, flags, exit codes, `--project`/`--deep`/`--allow-run`, tool-arg parsing, help generation.
- MCP: stdio JSON-RPC, server name, `--all-tools`/`--restricted`, env vars, 8 MiB / 80 KiB budgets, toolsets,
  meta-tools, `evidence://` resources, prompts.
- Clean-room allow-list contents; managed/native/runtime/tool parameter names quoted above.
- Client config paths and shapes from `crates/setup/src/clients.rs`.
- Prism install: `D:\Prism`, 328 files / 171 MB, `prism.exe` PE32+ x64 GUI **without** CLR directory, `.prism` →
  `Prism.DocumentBundle` → `"D:\Prism\prism.exe" "%1"`, `.pzt` is XML, `PrismXMLSchema.xml` present.
- 0.6.1 vs 0.7.0 tool diff (8 tools).

**Not verified here** (no Rust, and the task scoped writes to this folder): a real build, a real run of the portable
binary, signature verification of the release assets, Prism UI trees, and any Prism feature trace. Everything in
§4 is a plan; §6/§7 commands are shape-correct against the source but the option names beyond the ones quoted
should be confirmed once with `--help`.

## Appendix B — where each fact came from

| Topic | File |
|---|---|
| Workspace, versions, patches, targets | `Cargo.toml` |
| CLI commands, flags, exit codes, `with_target` | `apps/craft-anything-cli/src/main.rs` |
| Flag/positional/JSON parsing, help text | `apps/craft-anything-cli/src/tool_args.rs` |
| `rebuild` flags and run loop | `apps/craft-anything-cli/src/rebuild_cmd.rs` |
| `setup` / `doctor` / `uninstall` | `apps/craft-anything-cli/src/setup_cmd.rs` |
| Tool inventory (303 shipped / 311 source) | `docs/tools.md` @ `v0.6.1` and local |
| Which tools actually work | `docs/tool-status.md` |
| Clean-room allow-list | `crates/engine/src/clean_room.rs` |
| MCP server, toolsets, budgets | `crates/mcp/src/lib.rs` |
| Tool params quoted above | `crates/engine/src/tools/{session_tools,window_tools,apple_runtime,process_tools,managed_tools}.rs` |
| Client config paths/shapes | `crates/setup/src/clients.rs`, `plan.rs` |
| Config dir and portable mode | `crates/engine/src/settings.rs` |
| Project/evidence file formats | `docs/file-formats.md` |
| Rebuild kinds, checks, stacks | `crates/ai/src/rebuild/kinds/app.rs`, `stacks.toml` |
| Windows packaging artifacts | `packaging/windows/package.ps1`, `nightly.ps1` |
| GUI renderer behaviour on Windows | `docs/STATUS.md` “Windows renderer fallback” |
