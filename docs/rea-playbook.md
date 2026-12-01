# REA on Windows: operational playbook for GraphPad Prism 11.2.0

Scope: run `rea-agents` 7.0.0 from the local checkout on Windows x64, drive it against
`D:\Prism` (native x64 `prism.exe` + managed `BridgeCLR.dll` / `UILib.dll` + WPF/WebView2 UI),
collect evidence, and feed REA's evidence exports into a clean-room reconstruction of Prism's
document format and UI flows.

Every claim below was checked in this session against one of: the checkout's source
(`src/`, `scripts/`, `native/windows/`), its docs, or the installed Prism tree. Where a fact is
inference it says so. Nothing here was executed against Prism; the REA runtime is not built yet
(see §0).

Source-of-truth files referenced throughout (read them, they are the contract):

- `D:\skill大全\MCP\REA\AGENTS.md`, `D:\skill大全\MCP\REA\CONTRIBUTING.md` ("Windows source checkouts")
- `D:\skill大全\MCP\REA\docs\reference\supported-targets.md`
- `D:\skill大全\MCP\REA\docs\getting-started\cli.md`
- `D:\skill大全\MCP\REA\docs\providers\windows-ghidra-p0.md`
- `D:\skill大全\MCP\REA\src\windows\WindowsNativeLoader.ts`, `scripts\rea.mjs`, `scripts\lib\runtime-admission.mjs`
- `D:\skill大全\MCP\REA\tests\process-global\windowsNativeControlCapability.test.ts`
- `D:\skill大全\MCP\REA\tests\process-global\windowsRuntimeAdmission.test.ts`

---

## 0. State of this machine, verified

| Fact | Observed | Consequence |
| --- | --- | --- |
| `node -v` | `v24.20.0` | **Below the admitted floor.** `engines.node` is `^22.23.4 \|\| ^24.22.1 \|\| >=26.12.1`; `24.20.0` fails all three clauses. |
| `scripts/lib/runtime-admission.mjs` | `satisfiesNodeRange` rejects the whole process before any command | `node scripts/rea.mjs …` exits 1 with `REA requires Node.js 22.x (>=22.23.4), 24.x (>=24.22.1), 26.12.1+; this process runs Node.js 24.20.0.` |
| `D:\skill大全\MCP\REA\.npmrc` | `engine-strict=true` | `npm ci` / `npm install` also refuse under an out-of-range Node. The portable Node is not optional. |
| `npm` via PowerShell | `npm.ps1` blocked: "在此系统上禁止运行脚本" (ExecutionPolicy) | Always call `npm.cmd`, never `npm` / `npm.ps1`, from PowerShell. |
| `git` | not on PATH | `prepare.mjs` runs `husky` only if `node_modules/husky/index.js` exists; set `HUSKY=0` to keep `npm ci` from reaching a git-dependent step. |
| `node_modules/` | absent | Install required. |
| `dist/` | absent | Runtime build required (`npm run compile`, §1). |
| `native/windows/build/` | absent (only `src/`, `README.md`) | **Windows native controls unavailable from this checkout.** Ghidra-on-Windows, JADX, Cutter bridge, IDA headless and `run-exclusive` scripts are all gated on it. |
| `scripts/build-windows-native.mjs` | throws `The Windows x64 artifact build lane currently requires Linux and MinGW-w64.` | The addon cannot be built on Windows, by design. See §1.5 for the ways around it. |
| `D:\Prism` | present | Target, see Appendix A. |
| `D:\skill大全\MCP\prism-windows-mcp\docs` | only `script_helper.txt` | This file is new; no other project files were touched. |

REA's Windows native addon exports exactly three areas — filesystem, private DACL runtime, owned
process/Job Object (`native/windows/src/{addon.cc,filesystem.cc,process.cc}`). It is not a window
or accessibility API. That single fact drives §3 and §4.

---

## 1. Running REA on Windows from this checkout

### 1.1 Node

Use a Node that satisfies the range. Any of these is fine:

```powershell
# portable Node 24.22.1+ (recommended: matches .nvmrc's 24.x line)
$env:PATH = 'D:\tools\node-v24.22.1-win-x64;' + $env:PATH
node -v          # must print v24.22.1 or newer 24.x, or 22.23.4+, or >=26.12.1
```

Do not "fix" this by setting `--force` or by clearing `engines`: `scripts/rea.mjs` calls
`unsupportedRuntimeMessage()` itself, before any import, and exits 1.

### 1.2 Install (registry resets → mirror)

`registry.npmjs.org` resets in this environment; `registry.npmmirror.com` works. Set it per
invocation so no global config is written outside the project:

```powershell
Set-Location 'D:\skill大全\MCP\REA'
$env:HUSKY = '0'
npm.cmd ci --registry=https://registry.npmmirror.com --ignore-scripts
```

- `--ignore-scripts` keeps installs non-network at postinstall time. It also skips `frida`'s
  prebuilt download; `frida` is an *optional* dependency and nothing in the Prism lanes needs it.
- If a later command reports a missing platform binary (`rolldown`, `@lydell/node-pty`), rerun
  without `--ignore-scripts` but keep `HUSKY=0`.
- If `ci` refuses on the lockfile, fall back to
  `npm.cmd install --registry=https://registry.npmmirror.com --ignore-scripts --no-audit --no-fund`
  and note the resulting tree is no longer the locked one.

### 1.3 Build the runtime (`npm run compile`, **not** `npm run build`)

`npm run build` / `npm run build:cached` route through `scripts/run-exclusive.mjs`, which on
Windows takes the artifact lock via the native Job Object. Without the addon that fails, and a
failed build does not produce `dist/`.

`npm run compile` is the same compile pipeline without the exclusive lock:

```powershell
Set-Location 'D:\skill大全\MCP\REA'
npm.cmd run compile
```

(`compile` does no network I/O, so the registry mirror is irrelevant here — it matters only for
`npm ci` / `install`.)

What that runs: `clean-build-output` → `tsc -p tsconfig.build.json` → `record-catalog-digests` →
`record-mcp-catalog` → `record-cli-commands` → `bundle-runtime`. `bundle-runtime` is what emits the
five entry files `scripts/rea.mjs` imports: `dist/cli-runtime/{cli,cliOneShot,cliBuiltinArguments,cliResultOutput,mcpDoctor}.js`
plus `dist/mcp/main.js`. If `dist/` exists but those files do not, the launcher prints
"missing compiled runtime" and exits 1 — re-run `npm run compile`.

Verify:

```powershell
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' --help
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' providers --json
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' doctor --json
```

### 1.4 The `rea` entry command

The package bin is `scripts/rea.mjs` (`bin: { rea, rea-agents }`). Two supported forms:

```powershell
# A. explicit, no PATH changes — use this in scripts and agent configs
$REA = 'D:\skill大全\MCP\REA\scripts\rea.mjs'
node $REA inspect-pe-imports 'D:\Prism\prism.exe' --json

# B. link once, then `rea` anywhere (same runtime must be first on PATH)
Set-Location 'D:\skill大全\MCP\REA'
npm.cmd link
rea --help
```

Never use `npx rea-agents` from inside this checkout — npm resolves the checkout itself and the
invocation can fail (documented in `docs/getting-started/installation.md`, "Run REA from a checkout").

### 1.5 Windows native addon: three options for the gated capabilities

The addon is `native/windows/build/rea-windows-x64.node` + `manifest.json`; the loader validates
package version, ABI (Node-API 8), x64 and SHA-256 against the manifest before granting authority
(`src/windows/WindowsNativeLoader.ts`). Git ignores the directory; the npm tarball ships it.

**Option A — published tarball for the native-control lanes (fastest, no Linux).**

```powershell
New-Item -ItemType Directory -Force 'D:\rea-native' | Out-Null
Set-Location 'D:\rea-native'
npm.cmd pack rea-agents@7.0.0 --registry=https://registry.npmmirror.com
tar -xzf (Get-ChildItem 'rea-agents-7.0.0.tgz' | Select-Object -First 1).Name   # bsdtar ships with Windows 10+
# copy the two files into the checkout (they are gitignored build outputs, not source)
New-Item -ItemType Directory -Force 'D:\skill大全\MCP\REA\native\windows\build' | Out-Null
Copy-Item 'D:\rea-native\package\native\windows\build\rea-windows-x64.node' 'D:\skill大全\MCP\REA\native\windows\build\' -Force
Copy-Item 'D:\rea-native\package\native\windows\build\manifest.json'       'D:\skill大全\MCP\REA\native\windows\build\' -Force
```

The manifest carries the package version, so the copy must be the same `7.0.0` the checkout
declares, and the Node-API version must be ≥ 8 (any admitted Node is). Confirm with
`rea doctor --json` — look for the `temp_directory` check and no `windows_native_failure`.

**Option B — build the addon on Linux/WSL + MinGW-w64, copy back.**
Per `native/windows/README.md` and `CONTRIBUTING.md`: the lane needs Linux, `x86_64-w64-mingw32-g++`,
`x86_64-w64-mingw32-dlltool` and `tar`; it downloads Node 22.19.0 headers and verifies them against
`SHASUMS256.txt`:

```bash
# inside WSL2/Linux, on the same checkout
npm run build:windows-native
npm run verify:windows-native:artifact
```

Then copy `native/windows/build/*` to the Windows checkout. Option B is only worth it for
reproducibility; Option A is the working path today.

**Option C — work without it.** Everything in §2 marked "static" and the entire browser/managed/JS
families run without the addon. Only Ghidra-on-Windows, JADX, Cutter bridge, IDA *headless* and the
`run-exclusive` scripts need it.

`run-exclusive` scripts (`npm run build`, `npm run test:prepare`, `npm run check:*`, most
`verify:*`) are therefore off the table on a bare Windows checkout. `npm run compile`,
`npm run docs:build`, and direct `node scripts/rea.mjs` invocations are not.

---

## 2. CLI commands that matter for Prism

Global conventions, from `docs/getting-started/cli.md`:

- Options are kebab-case; unknown flags fail `PARSE_ERROR` before the command runs.
- `--json` is the machine format (indented on a TTY, compact when piped). Default terminal format
  is TOON. `--format jsonl|md|csv|tsv` are alternatives; `--timings` writes one JSON timing record
  to **stderr**; `--filter-output PATH` selects fields; `--token-count` / `--token-limit` size output.
- Producers write full Evidence with `--evidence_output <new-file>.json`; consumers read saved
  records with `--evidence-bundle <file>.json`. Existing outputs are never overwritten (`--overwrite`
  is explicit).
- `--detail summary` requires `--evidence_output` (it retains the complete record and returns the
  summary). Omit `--detail` (or use `complete`) for the full inline record.
- Exit status: `0` completed (partial evidence, unknowns and warnings still exit 0), `1` could not
  complete, `3` only for `audit-release-exposure --fail_on`, `128+N` signal-derived.
- Paths must be absolute for MCP inputs and are resolved from the CWD on the CLI. `-` reads one JSON
  request from stdin (8 MiB, no BOM).

### 2.1 PE / native binary, static (no external tool, Windows-safe)

| CLI | MCP tool | What it returns |
| --- | --- | --- |
| `rea inspect-pe-imports PATH --json` | `inspect_pe_imports` | Import + delay-load DLLs/functions, `iat_rva`/`iat_va`, pefile-compatible `imphash.md5` |
| `rea inspect-pe-resources PATH --json` | `inspect_pe_resources` | Resource-tree inventory (dialogs, strings, manifests, RT_* entries) |
| `rea inspect-pe-certificates PATH --json` | `inspect_pe_certificates` | Authenticode WIN_CERTIFICATE, PKCS#7 signer/X.509 fields |
| `rea inspect-pe-load-config PATH --json` | `inspect_pe_load_config` | Load-config directory, TLS callbacks, CFG flags |
| `rea inspect-pe-overlay PATH --json` | `inspect_pe_overlay` | Bytes appended after the last section |
| `rea inspect-pe-unwind-ranges PATH --json` | `inspect_pe_unwind_ranges` | `.pdata` runtime-function entries |
| `rea inspect-binary-hardening PATH --json` | `inspect_binary_hardening` | PIE/ASLR, NX/DEP, CFG, section flags for PE |
| `rea inspect-native-exports PATH --json` | `inspect_native_exports` | Export table rows, forwarded names |
| `rea inspect-byte-entropy PATH --json` | `inspect_byte_entropy` | Entropy windows (packer hypothesis, not proof) |
| `rea inspect-dwarf-units PATH --json` | `inspect_dwarf_units` | DWARF compile units (works on PE too) |
| `rea inspect-windows-shortcut PATH --json` | `inspect_windows_shortcut` | `.lnk` target/args/ExtraData (useful for Start-menu shortcuts) |
| `rea inspect-artifact PATH --json` | `inspect_artifact` | Archive/container inventory; also .NET single-file bundle members |
| `rea extract-artifact PATH --json` | `extract_artifact` | Materializes members into a fresh owned directory |

Not applicable to Windows PE: `inspect-native-initializers` (ELF/Mach-O only),
`inspect-binary-layout` (host-restricted `binaryLayout`, pwntools on Linux x64),
`inspect-macho-function-starts`, `inspect-elf-*`, `inspect-apple-ips`.

Both `prism.exe` and `Core.dll` are PE32+ without a CLI directory, so the PE reader set above is the
whole static story for them; there is nothing managed to inspect in `Core.dll`.

### 2.2 .NET assemblies (static only, no engine needed) — Windows-safe

`.NET assemblies` in `supported-targets.md` lists requirement "None (static only)". No provider, no
native addon, no Ghidra.

| CLI | MCP tool | Notes |
| --- | --- | --- |
| `rea inspect-managed-artifact PATH --json` | `inspect_managed_artifact` | PE/CLI identity: `il_only`, `requires_32bit`, `strong_name_signed`, `native_entry_point`, metadata version, MVID |
| `rea inspect-managed-members PATH [--type Full.Name]… --json` | `inspect_managed_members` | Types, methods, fields, method bodies (IL size, `il_sha256`, `normalized_il_sha256`), user-string literals, member refs, call edges |
| `rea inspect-managed-members PATH --type X --detail summary --evidence_output members.json --json` | (same) | Summary + complete bundle; page it later with `inspect-analysis-view` |
| `rea inspect-managed-native-boundaries PATH --json` | `inspect_managed_native_boundaries` | ModuleRefs, P/Invoke imports, native implementations — this is how you prove which `prism.exe` entry points the managed code calls |
| `rea compare-managed-members LEFT RIGHT [--type X] --json` | `compare_managed_members` | Exact-token/signature comparison of two builds (e.g. Prism 11.1 vs 11.2) |
| `rea import-managed-reconstruction request.json --evidence-bundle static.json --json` | `import_managed_reconstruction` | Imports decompiler text (ilspycmd) keyed to exact `token` + `signature_sha256` + `normalized_il_sha256` |
| `rea verify-managed-native-boundaries request.json --evidence-bundle … --json` | `verify_managed_native_boundaries` | Checks managed P/Invoke declarations against native export evidence |
| `rea project-managed-application-graph request.json --evidence-bundle … --json` | `project_managed_application_graph` | Managed call graph projection |

REA does **not** decompile CIL to C#. `REA_ILSPY_CMD_PATH` is only a `rea doctor` probe of a
caller-supplied `ilspycmd`; the decompiler text enters REA through
`import-managed-reconstruction` as caller-supplied JSON (see §5.3).

Prism's two managed files are not the same shape — confirmed in Appendix A:
`BridgeCLR.dll` is C++/CLI (CorFlags `0x00000010`, native entry point, mixed-mode),
`UILib.dll` is AnyCPU IL-only WPF (CorFlags `0x00000001`).

### 2.3 Native decompilation (provider required) — Windows status per provider

| CLI | MCP tool | Provider |
| --- | --- | --- |
| `rea inspect PATH --provider ghidra --json` | `open_binary` + native inspection | Ghidra |
| `rea analyze PATH --provider ghidra --json` | `binary_overview` / analysis | Ghidra |
| `rea list-procedures PATH --provider ghidra --detail summary --evidence_output procs.json --json` | `list_procedures` | Ghidra |
| `rea function PATH NAME_OR_ADDR --provider ghidra --json` | `procedure_info` / `analyze_function` dossier | Ghidra |
| `rea decompile PATH 0xADDR --provider ghidra --json` | `decompile` | Ghidra |
| `rea xrefs PATH 0xADDR --provider ghidra --json` | `xrefs` | Ghidra |
| `rea search PATH "PATTERN" --provider ghidra --json` (add `--kind procedures`/`--kind strings` to narrow) | `search_procedures` / `search_strings` | Ghidra |
| `rea match-native-functions request.json --source_bundle left.json --source_bundle right.json --evidence_output match.json --json` | `match_native_functions` | **None** — consumes two `list_procedures` inventories, opens nothing |

Provider matrix for a Windows x64 host (`supported-targets.md`, `windows-ghidra-p0.md`,
`ida-provider.md`, `kuna-provider.md`, `reverse-engineering-tools.md`):

| Provider | Windows x64 | Required |
| --- | --- | --- |
| Ghidra | **experimental P0, read-only** — 27 inventory/memory/function operations; annotations, `set_address_name(s)`, `define_native_data_types` return `capability_unavailable` | Ghidra distribution + full 64-bit JDK, `GHIDRA_INSTALL_DIR`, `JAVA_HOME`, **and the Windows native addon** |
| IDA Pro | Headless (idalib database-supervisor) **needs the addon** (private-DACL workspace + input copy); the attached GUI profile proxies a caller-started loopback MCP supervisor and does not copy the binary | `REA_IDA_MCP_CONFIG` → a JSON registration naming `"protocol": "native"`; opens the *original* binary, not `.i64` |
| Hopper | no | macOS only |
| Kuna | **refused before any target opens** ("Kuna still runs only on Linux and macOS") | — |
| Cutter | bridge available on Windows (`%LOCALAPPDATA%\REA\CutterBridge`) | Cutter + `bridge/cutter/rea_bridge.py` **and the addon** (`CutterBridgeClient` calls `requireWindowsNativeAuthority`) |
| objdump / Rizin | works — `inspect-with-objdump`, `execute-rizin-command`; REA searches `PATH`+`PATHEXT` because Windows would otherwise also search the CWD | caller-installed binaries (`REA_OBJDUMP_COMMAND`, `REA_RIZIN_COMMAND`) |
| GDB / Rizin debug sessions | **unsupported** ("owned Job Object cleanup can terminate debugger inferiors") | Linux only |

Practical consequence: on a checkout *without* the addon, Prism's native decompilation has two
Windows paths — an **attached IDA GUI** supervisor, or **objdump/Rizin** static inspection. With
Option A (published addon) **Ghidra P0** also opens up, read-only, at a 330 s default cold-start
budget (`REA_GHIDRA_STARTUP_TIMEOUT_MS`).

### 2.4 Desktop-application commands — read this before planning Prism GUI work

| CLI | MCP tool | Host | What it does |
| --- | --- | --- | --- |
| `rea inspect-desktop-application PATH [--detail summary --evidence_output app.json] [--json]` | `inspect_desktop_application` | **any**, no provider | Bounded directory + header inspection of an installation directory: runtime candidates (.NET / Unity / IL2CPP / Godot / GameMaker / Unreal / Electron / native), supporting files, component markers (Qt, SDL, wxWidgets, GTK, MSVC runtime — file-name conventions with `runtime_presence: "unknown"`), grouped next probes |
| `rea capture-desktop-application …` | `capture_desktop_application` | **Linux/X11 only** | Launches an installed Linux app, records windows (`xprop`) and home-directory state at checkpoints |
| `rea inspect-desktop-application-state CAPTURE --json` | `inspect_desktop_application_state` | Linux captures | Reads a capture folder into roles, typed views per version, kinds of change |
| `rea export-desktop-application CAPTURE DIR --json` | `export_desktop_application` | Linux captures | Writes an agentenv "computer" bundle: class, `env.toml`, skill, seed |
| `rea describe-desktop-application-task CAPTURE --json` | `describe_desktop_application_task` | Linux captures | Change summary between checkpoints + a task draft for export |

`docs/desktop-application-capture.md` is explicit: "`rea capture-desktop-application` launches an
installed Linux desktop application… Capture runs on Linux with an X11 display: `DISPLAY` must be
set, and `xprop` … must be installed… Other hosts are refused before anything is."
`src/application/desktop/DesktopApplicationCapture.ts` hardcodes `platform: "linux"`, and
`src/desktop/DesktopCaptureProvider.ts` calls `inspectLinuxApplication`. **There is no Windows
desktop capture, state, export or task pipeline.** What remains on Windows is
`inspect-desktop-application`, which is static and does not run Prism.

### 2.5 Evidence, snapshots, views, reconstruction

| CLI | MCP tool / prompt | Purpose |
| --- | --- | --- |
| `rea evidence-export IN OUT` | `export_evidence_bundle` | Canonicalize/validate a bundle; writes a new file |
| `rea evidence-import BUNDLE` | `import_evidence_bundle` | Authenticate a bundle in-process (MCP: retains it in the session) |
| `rea inspect-evidence-bundle '{"path":"…","detail":"summary","offset":0,"limit":64}' --json` | `inspect_evidence_bundle` | Page bundle metadata and find records by operation |
| `rea compare LEFT RIGHT [--record_pairs …] --json` | `compare_bundles` | Compare two bundles by record identity |
| `rea inspect-analysis-view request.json` | `inspect_analysis_view` | Project any supported view (summary, page, files, occurrences, steps, …) from inline/file/bundle Evidence |
| `rea inspect-analysis-settings` / `rea update-analysis-settings` | `inspect_analysis_settings`, `update_analysis_settings` | Read/raise runtime limits without restarting |
| `rea build-reconstruction-obligation-ledger REQUEST --json` | `build_reconstruction_obligation_ledger` | Evidence → deterministic obligation list with closure status |
| `rea evaluate-reconstruction-coverage coverage.json --json` | `evaluate_reconstruction_coverage` | Evaluate a coverage workspace for a `boundary_id` |
| — (MCP prompt) | `verify_reconstruction` | Renders the workflow that evaluates a finite reconstruction spec against retained comparison Evidence |
| — (MCP prompt) | `audit_residual_unknowns` | Renders the open-unknown audit workflow |
| — (MCP tool) | `guided_workflows` | `action: "list"` / `"render"` for all six prompts without prompt support |

Snapshots: `--snapshot <file>` reuses an exact prior result (same target bytes, operation,
parameters, provider, settings); use them when you must re-query a Ghidra session without paying the
cold import again.

---

## 3. MCP server and tool surface

### 3.1 Start it

```powershell
# stdio — what an MCP client launches
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' mcp

# streamable HTTP on loopback for one local client
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' mcp --http --port 8765

# diagnose a failing startup; reports child logs, drains the process family it owns
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' mcp doctor --json
```

`rea <command> --mcp` is removed (`MCP_MODE_REMOVED`). The HTTP listener serves **one client at a
time**; a new client takes over an abandoned session, so no restart is needed after a crashed
client. A non-loopback bind requires `--allowed-hosts` / `MCP_ALLOWED_HOSTS`. The announced URL goes
to **stderr** as one JSON log line, never stdout.

Register with a client explicitly, previewing first:

```powershell
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' setup --client <client-id> --dry-run --json
node 'D:\skill大全\MCP\REA\scripts\rea.mjs' setup --client <client-id> --yes --json
```

Client IDs from `docs/getting-started/installation.md` include `claude_code`, `codex`, `cursor`,
`vscode`, `gemini`, `grok`, `cline-vscode`, `copilot`, `deepseek`… `rea setup` writes an additive,
idempotent, backed-up registration and pins the current runtime + entrypoint. For a manual
registration the shape is (paths must be absolute, no `npx`):

```json
{
  "mcpServers": {
    "rea": {
      "command": "D:\\tools\\node-v24.22.1-win-x64\\node.exe",
      "args": ["D:\\skill大全\\MCP\\REA\\scripts\\rea.mjs", "mcp"],
      "env": {
        "REA_ANALYSIS_PROVIDER": "ghidra",
        "GHIDRA_INSTALL_DIR": "C:\\tools\\ghidra_12.2_PUBLIC",
        "JAVA_HOME": "C:\\tools\\jdk-25",
        "TMP": "C:\\rea-tmp",
        "TEMP": "C:\\rea-tmp"
      }
    }
  }
}
```

`REA_MCP_TOOL_FAMILIES` narrows the advertised catalog per registration; prompts and tools are
scoped consistently, so guidance never points at a disabled call.

### 3.2 Tool groups (names verified in `src/contracts/**`)

Native session and deep analysis: `open_binary`, `open_native`, `close_binary`, `list_procedures`,
`procedure_info`, `procedure_assembly`, `procedure_pseudo_code`, `procedure_callees`,
`procedure_callers`, `procedure_references`, `read_function_instructions`, `list_segments`,
`list_strings`, `list_names`, `list_documents`, `search_procedures`, `search_strings`,
`search_bytes`, `read_bytes`, `address_to_file_offset`, `xrefs`, `resolve_native_call_targets`,
`resolve_containing_procedure`, `inspect_native_instruction`, `inspect_native_load_image`,
`inspect_native_data_type`, `decompile`, `batch_decompile`, `decompile_all`, `binary_overview`,
`get_call_graph`, `trace_call_path`, `trace_feature`, `find_xrefs_to_name`, `analyze_function`,
`compare_functions`, `match_native_functions`, plus Ghidra/IDA edit operations
(`annotate_native_function`, `set_address_name`, `define_native_data_types` — **unavailable on
Windows P0**).

Static PE/artifact: the tools listed in §2.1 plus `inspect_artifact`, `extract_artifact`,
`compare_artifacts`.

Managed: `inspect_managed_artifact`, `inspect_managed_members`,
`inspect_managed_native_boundaries`, `compare_managed_members`,
`import_managed_reconstruction`, `verify_managed_native_boundaries`,
`project_managed_application_graph`.

Desktop: `inspect_desktop_application`, `capture_desktop_application`,
`inspect_desktop_application_state`, `export_desktop_application`,
`describe_desktop_application_task`, plus the agentenv build family (`start_build_computer`,
`act_on_build_computer`, `start_build_capture`, `check_build_task`, `measure_build_task`,
`export_build_environment`, …) which is a Linux "build computer" concept.

Browser / WebView2 (attach or launch a Chromium-family target): `list_browser_targets`,
`inspect_web_page`, `capture_web_screenshot`, `observe_web_session`, `analyze_web_bundle`,
`discover_webmcp_tools`, `capture_browser_scenario`, `validate_browser_scenario`,
`compare_web_captures`, `compare_web_screenshots`, `inspect_web_event_listeners`,
`export_web_scripts`, `trace_web_module_imports`, `trace_web_source_location`,
`compare_static_and_observed_endpoints`.

JavaScript / Electron: `analyze_javascript_application`, `trace_application_feature`,
`trace_javascript_semantics`, `compare_application_versions`, `compare_javascript_export_shapes`,
`compare_source_to_bundle`, `reconcile_javascript_runtime`, `recover_javascript_sources`,
`project_*_application_graph`, `audit_release_exposure`, `inspect_electron_fuses`,
`inspect_electron_page`, `capture_electron_scenario`, `observe_javascript_runtime`,
`list_javascript_runtime_targets`.

Evidence / session / limits: `inspect_analysis_view`, `inspect_analysis_settings`,
`update_analysis_settings`, `export_evidence_bundle`, `import_evidence_bundle`,
`inspect_evidence_bundle`, `get_evidence_bundle`, `compare_bundles`,
`evaluate_reconstruction_coverage`, `build_reconstruction_obligation_ledger`, `guided_workflows`,
`search_guidance`, `read_guidance_section`, `discover_tools`, `inspect_api_contract`,
`inspect_byte_entropy`, `session/binary_session`, `binary_session`.

**Native UI tools — macOS only.** `observe_native_ui` and `capture_native_ui_scenario` (plus the
enhanced `trace_native_ui_action`) are implemented by `src/native/NativeMacOSProvider.ts` over
`bridge/native/ReaNativeUI.swift` and the AX API: their own descriptions say "Click uses AXPress;
scroll uses AXIncrement/AXDecrement; key-entry sets the selected element's AXValue…".
`NATIVE_UI_ACTION_OPERATIONS` composes `authored_ui_dispatch` (Interface Builder). There is no
Windows branch, no UIA import, and no user32 surface in the addon. On Windows these tools are
advertised as unavailable, with `capability_unavailable` on use.

Prompts (6): `investigate_feature`, `compare_application_versions`, `verify_reconstruction`,
`trace_crash`, `audit_residual_unknowns`, `prepare_bounded_process_capture`. They render guidance;
they do not call tools or inspect targets.

---

## 4. Can REA capture or automate Prism's Windows GUI (UIA)? — No. What it gives you instead

### 4.1 The straight answer

REA has **no Windows UI Automation, MSAA, or user32 input path**. Evidence, all checkable:

1. `native/windows/src/` contains `addon.cc`, `filesystem.cc`, `process.cc`, `authority.hpp`,
   `private_dacl.hpp`, `handle_close.hpp` — filesystem identity, private DACL runtime, Job Object
   process ownership. No `UIAutomation.h`, no `EnumWindows`, no `SendInput`.
2. `src/native/` is macOS-shaped: `NativeMacOSProvider.ts`, `NativeMachoInspection.ts`,
   `Apple*`. The only native-UI implementation and all three of its bridge scripts are Swift.
3. The desktop application family is explicitly Linux (`§2.4`).
4. `docs/reference/supported-targets.md` lists no Windows GUI-observation target at all; "Desktop
   installations" returns "runtime candidates, supporting files, component markers and next probes"
   — static file facts, not a control tree.
5. The Windows-capability tests confirm the addon's remit: `windowsNativeControlCapability.test.ts`
   exercises a *Job Object memory limit* capability, `windowsRuntimeAdmission.test.ts` exercises
   private-runtime allocation error mapping, `windowsOwnedCommand.test.ts` exercises owned process
   trees and cleanup. None mentions windows, controls or accessibility.

So: **REA cannot produce a UIA tree, cannot click a Prism dialog, and cannot drive `prism.exe`.**
Do not build the Prism automation plan on a capability that does not exist; build it on the three
surfaces that do (4.3–4.5), and take the UIA tree from an out-of-band enumerator (4.6).

### 4.2 What REA *does* produce for a Windows app directory

`inspect-desktop-application` on `D:\Prism` yields: candidate runtimes with the exact witness used
(for Prism, the CLI/PE facts that make `BridgeCLR.dll` and `UILib.dll` .NET candidates while
`prism.exe` and `Core.dll` stay native), supporting file paths + counts, component markers from the
set it recognises (Qt, SDL, wxWidgets, GTK, MSVC runtime — markers are file-name conventions with
`runtime_presence: "unknown"`, so WPF/WebView2 are *not* among them), per-file
`read_status`/`ranges`/`facts`/`issues`, snapshot SHA-256, ranked `next_probes` (for a native main
executable these are `inspect_pe_imports` and `inspect_pe_resources`), and bounded coverage counters.
That is the correct first call: it tells you which analysis path each file deserves, with evidence.

### 4.3 Surface 1 — Prism's shipped web bundle (WebView2 content), static

Prism 11 ships a React web app under `D:\Prism\isul\offlineBundle` (Appendix A.4). REA's JavaScript
family reads it with **no browser, no provider, no addon**:

```powershell
$REA = 'D:\skill大全\MCP\REA\scripts\rea.mjs'
node $REA analyze-javascript-application 'D:\Prism\isul\offlineBundle' --json > D:\prism-work\web-app.json
node $REA inspect-analysis-view req.json   # {"source":{"kind":"evidence-file","path":"D:\\prism-work\\web-app.json"},"view":{"kind":"summary"}}
```

You get modules, imports, route/entry facts, source maps where shipped, and Electron boundary facts
where the code has them. For a WebView2 bundle the host bridge is not a first-class REA boundary:
the bridge site is `chrome.webview.postMessage` / `window.chrome.webview.addEventListener('message')`,
so once the graph is in hand, grep the retained module evidence for `chrome.webview` and treat those
calls as the native boundary to verify against §4.4 network metadata and `BridgeCLR.dll`/`UILib.dll`
P/Invoke evidence. This is where the WebView2 UI's actual logic lives; the WPF shell is thin by
comparison.

### 4.4 Surface 2 — WebView2 over CDP (live DOM/accessibility/screenshots)

WebView2 is Chromium, so if the embedded browser is started with remote debugging, REA attaches as
it would to Chrome/Edge. The endpoint must be literal loopback (`http://127.0.0.1:PORT`); `localhost`,
LAN addresses, `https:`/`wss:`, credentials, queries and non-root paths are refused.

```powershell
# 1. launch Prism with the WebView2 runtime told to expose CDP
$env:WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS = '--remote-debugging-port=9222'
Start-Process 'D:\Prism\prism.exe'
Start-Sleep -Seconds 8
netstat -ano | Select-String ':9222'          # confirm the listener exists before attaching

# 2. enumerate targets and capture
node $REA list-browser-targets http://127.0.0.1:9222 --json
node $REA inspect-web-page http://127.0.0.1:9222 TARGET_ID `
  --observation-ms 1000 `
  --include-accessibility-text --include-script-sources `
  --include-storage-keys --include-json-body-shapes `
  --json > D:\prism-work\webview-page.json
node $REA capture-web-screenshot http://127.0.0.1:9222 TARGET_ID --json > D:\prism-work\webview-shot.json
node $REA observe-web-session  http://127.0.0.1:9222 TARGET_ID --observation-ms 10000 --json
node $REA analyze-web-bundle   http://127.0.0.1:9222 TARGET_ID --json   # CDP-bound: endpoint + target, not a file path
```

Evidence artifacts you actually get, and why each is automation-relevant:

| Artifact | Where it lands | Use |
| --- | --- | --- |
| DOM structure + accessibility nodes (role/name, optionally text) | `inspect_web_page` result | Stable selectors and control identifiers for the web surface |
| Content-addressed PNG of the visible viewport | `capture_web_screenshot` | Visual regression baseline; feeds `compare_web_screenshots` and visual reconstruction claims |
| Script inventory + optional script sources | same call | Which bundles implement the screen; pairs with §4.3 |
| Attach-window network metadata (request/response shapes, counts) | same call | The gateway protocol between the web UI and Prism's native side |
| Storage **key names** (+ optional SHA-256 fingerprints) | same call | Session/licence state locations without exporting secrets |
| Behaviour deltas while *you* use the app | `observe_web_session` (arms, then waits) | Turn a manual GUI flow into an evidenced sequence |
| Scripted step outcomes + per-step captures | `capture_browser_scenario` | The only REA mechanism that "does" an action — and only inside a browser page |

`observe_web_session` writes JSON progress to stderr and the final Evidence to stdout: wait for
`rea_progress` with `phase: "browser_observation"`, `completed: 1`, `total: 2` before you interact,
and `completed: 2`, `terminal: true` when the window closes. That is how you synchronize a human (or
a UIA script) with REA's capture.

Limits worth knowing: 64 MiB per CDP WebSocket message; screenshots are viewport-bounded by a buffer
budget; storage *values* stay redacted even when fingerprints are requested.

### 4.5 Surface 3 — Prism's own macro/script surface (the supported automation path)

Prism ships a command-language macro system: `D:\Prism\SampleScripts\*.pzc` (e.g. `SetPath`,
`OpenOutput`, `ForEach *.txt`, `GoTo D 1`, `ClearTable`, `Import`, `WTable …`) documented by
`D:\Prism\ScriptHelper.rtf`, and `prism.exe` embeds the UTF-16 string `ScriptHelper`. `PrismSearchPlugin64.dll`
is the native search plugin surface. For *repeatable* automation of analysis workflows this is the
stable API — prefer it over pixel/UIA driving, and treat it as the behavioural oracle a
reconstruction must satisfy. REA's role here is to evidence it: `inspect-artifact` on `.pzc`/`.pzt`
corpora if you need inventories, and `verify_reconstruction` claims whose fixtures are macro runs.

### 4.6 The UIA tree itself: out-of-band, not REA

For WPF control identifiers (Prism's shell is WPF — `UILib.dll` IL-only + `Microsoft.Web.WebView2.Wpf.dll`),
enumerate UIA directly. This is deliberately outside REA, and the output is a first-class
reconstruction artifact (control identifiers = the automation contract):

```powershell
Add-Type -AssemblyName UIAutomationClient, UIAutomationTypes
$p = Get-Process prism | Where-Object { $_.MainWindowHandle -ne 0 } | Select-Object -First 1
$root = [System.Windows.Automation.AutomationElement]::FromHandle($p.MainWindowHandle)
$all = $root.FindAll(
  [System.Windows.Automation.TreeScope]::Descendants,
  [System.Windows.Automation.Condition]::TrueCondition)
$all | ForEach-Object {
  [pscustomobject]@{
    ControlType  = $_.Current.ControlType.ProgrammaticName
    Name         = $_.Current.Name
    AutomationId = $_.Current.AutomationId
    ClassName    = $_.Current.ClassName
    Framework    = $_.Current.FrameworkId
    Enabled      = $_.Current.IsEnabled
    X            = [int]$_.Current.BoundingRectangle.X
    Y            = [int]$_.Current.BoundingRectangle.Y
    W            = [int]$_.Current.BoundingRectangle.Width
    H            = [int]$_.Current.BoundingRectangle.Height
  }
} | Export-Csv -NoTypeInformation 'D:\prism-work\uia-tree.csv'
```

Record the same tree at two window states (empty project, project open) — the diff is the flow map.
`Framework` distinguishes `WPF` elements from `Chromium` WebView2 subtrees; the latter come back thin
over UIA, which is exactly why §4.4 exists.

---

## 5. Reconstruction workflow: evidence in, clean-room rebuild out

### 5.1 The corpus to collect for Prism

| # | Surface | Collection command | Authority |
| --- | --- | --- | --- |
| 1 | Installation inventory | `rea inspect-desktop-application D:\Prism --detail summary --evidence_output D:\prism-work\install.json --json` | `observed` (static) |
| 2 | Native image facts | `rea inspect-pe-imports`, `-pe-resources`, `-pe-certificates`, `-pe-load-config`, `-pe-overlay`, `-pe-unwind-ranges`, `-binary-hardening`, `-native-exports` on `prism.exe`, `Core.dll`, `PrismSearchPlugin64.dll` | `observed` |
| 3 | Managed identity + members | `rea inspect-managed-artifact` / `inspect-managed-members` on `BridgeCLR.dll`, `UILib.dll`, `en-US\UILib.resources.dll` | `observed` |
| 4 | Managed↔native contract | `rea inspect-managed-native-boundaries` on both managed files | `observed` |
| 5 | Document format | the schema + a corpus of shipped samples (§5.2) — plus, for writer behaviour, native decompilation of the XML writer | `shipped-artifact` / `controlled-replay` |
| 6 | Web UI logic | `rea analyze-javascript-application D:\Prism\isul\offlineBundle` | `observed` (static) |
| 7 | Web UI runtime | CDP captures per §4.4 | `controlled-replay` / `live-observation` |
| 8 | Desktop UI structure | UIA enumeration per §4.6 | `observed` (external to REA) |
| 9 | Automation surface | `.pzc` corpus + `ScriptHelper.rtf` + macro runs | `shipped-artifact` / `controlled-replay` |
| 10 | Native algorithms | Ghidra P0 or IDA on `prism.exe`; `match_native_functions` across versions | `observed`/`derived` |

Keep every producer call writing a bundle (`--evidence_output`), because reconstruction workflows
consume *records*, not the terminal text:

```powershell
$w = 'D:\prism-work'; New-Item -ItemType Directory -Force $w | Out-Null
node $REA inspect-pe-imports 'D:\Prism\prism.exe' --json > "$w\pe-imports.json"
node $REA inspect-managed-members 'D:\Prism\UILib.dll' --detail summary --evidence_output "$w\uil-members.json" --json > "$w\uil-summary.json"
node $REA inspect-managed-members 'D:\Prism\BridgeCLR.dll' --detail summary --evidence_output "$w\bridge-members.json" --json > "$w\bridge-summary.json"
node $REA inspect-managed-native-boundaries 'D:\Prism\BridgeCLR.dll' --json > "$w\bridge-boundaries.json"
node $REA analyze-javascript-application 'D:\Prism\isul\offlineBundle' --json > "$w\web-app.json"
```

`--detail summary` always needs `--evidence_output`; the summary's
`normalized_result.parent_evidence_id` is the handle every follow-up workflow wants (paging,
`match_native_functions`, `verify_reconstruction`, `inspect_analysis_view`).

### 5.2 Prism's document format — the ground truth already on disk

Prism 11 ships its own XML schema and a sample corpus. That is a clean-room gift: a normative
element/attribute declaration plus instances to check any reimplementation against.

- `D:\Prism\PrismXMLSchema.xml` — MS XML-Data schema, namespace `http://graphpad.com/prism/Prism.htm`,
  declares element types (`BR`, `b`, `i`, `sup`, `sub`, …) and attribute types (`Selected` boolean,
  `Highlighted` int, …). Note the header says "Prism 9.0" even in 11.2.0 — version your claims accordingly.
- `D:\Prism\SampleData\<TableKind>\*.pzfx` — XML projects across every table family (XY, Column,
  Grouped, Contingency, PartsOfWhole, Nested, MultipleVariables, Survival). e.g.
  `SampleData\MultipleVariables\Poisson Tutorial Dataset.pzfx` (24.3 KB) is a small read/write fixture.
- `D:\Prism\SampleData\*.xml` — tutorial documents that demonstrate stored analyses.
- `D:\Prism\Equations\*.pzt` — equation templates (binary; a format the schema does **not** cover).
- `D:\Prism\SampleScripts\*.pzc` — macro scripts; `D:\Prism\ScriptHelper.rtf` documents them.

Record claims against these as `shipped-artifact` evidence (`inspect-artifact` / direct reads inside
your own harness), and behavioural claims against `controlled-replay` (open sample → save → compare
bytes/structure). A schema-only claim is `derived`; it cannot close a replay obligation.

### 5.3 Managed reconstruction (C# side of Prism)

REA ingests decompiler output rather than running one. The document shape is fixed by
`src/contracts/managed/managedWorkflowExamples.ts`:

```json
{
  "static_members": { "...": "inspect_managed_members Evidence (or a retained reference)" },
  "decompiler": {
    "name": "ilspycmd",
    "version": "9.1.0.7988",
    "family": "ilspy",
    "executable_sha256": null,
    "options": ["--disable-updatecheck", "--type", "GraphPad.Prism.SomeType"]
  },
  "methods": [
    {
      "token": "0x06000001",
      "signature_sha256": "<from inspect_managed_members>",
      "normalized_il_sha256": "<from inspect_managed_members>",
      "reconstruction": {
        "kind": "decompiled-csharp",
        "language": "csharp",
        "text": "internal static void Main() { }",
        "source_path": "GraphPad.Prism.SomeType.cs",
        "start_line": 1,
        "end_line": 1
      }
    }
  ],
  "notes": ["decompiler output is inference, not observation"]
}
```

Run it:

```powershell
$env:REA_ILSPY_CMD_PATH = 'D:\tools\ilspycmd\ilspycmd.exe'   # recorded env; doctor audits it, REA never runs it
node $REA doctor --json --filter-output checks          # look at the ilspycmd check
node $REA import-managed-reconstruction D:\prism-work\recon.json --evidence-bundle D:\prism-work\uil-members.json --json
```

`rea doctor --provider` accepts only `hopper`, `ghidra`, `ida`, `jadx`, `kuna`, `desktop_build`
(`src/domain/doctorProviderIds.ts`); `ilspycmd`, `Ghidra`, `IDA`, `JADX` and `Kuna` checks appear in
the audit-wide or client-scoped report, where `REA_ILSPY_CMD_PATH` is validated as a runnable path.

The `token` + `signature_sha256` + `normalized_il_sha256` triple is what binds decompiled text to a
build; without it the import is refused or stays inference. This is how you get "this C# I wrote
corresponds to method 0x06000abc of UILib 11.2.0.346" instead of "roughly this".

### 5.4 Obligation ledger → coverage → closure

Two artifacts, two questions:

- **`build-reconstruction-obligation-ledger`** — "what must be rebuilt, and what proof closes each
  obligation?" It derives conservative candidate obligations from static application-graph facts and
  process captures, plus the `reviewed_obligations` you author (CLI parsing, protocol handlers,
  persistence/migration, native ABI, Electron/startup…). Each obligation declares
  `required_case_kinds`, `required_original_authority`, `required_fixture_authority`,
  `required_verifier_authority`, `requires_parser_type`, dependencies and residual unknowns. Closure
  needs a manifest binding with a unique owner, `owner_sha256`, every case fixture, and a verifier
  whose `enumerated_obligation_ids` includes the obligation. A green unit test cannot close a
  `packaged-process` obligation; a static-only source cannot close a runtime claim.
- **`evaluate-reconstruction-coverage`** — "is the replacement boundary actually covered?" Input is a
  strict workspace (`src/domain/reconstructionCoverage.ts`): `evidence_bundle`, `artifacts[]`
  (`artifact_id`, `artifact_sha256`, `version`, `environment_sha256`, `evidence_ids`), `surfaces[]`
  (`surface_id`, `family`, `artifact_id`, `occurrence_id`, `location`, `authority`,
  `dependency_surface_ids`, `evidence_ids`), `owners[]` (`implemented` with
  `owner_path`/`owner_export`/`owner_sha256`/`path_state`/`package_state`/`authority_route`, or
  `external`/`non-goal` with rationale), `claims[]` (`required_dimensions`,
  `required_authority` ∈ `shipped-artifact|controlled-replay|live-observation|external`),
  `verifier_contracts[]`, `verifier_results[]`, `package_proofs[]`,
  `residual_unknown_ids[]`, `contradictions[]`, `boundaries[]` (`required_surface_ids`,
  `required_claim_ids`, `required_package_proof_kinds`, `allowed_dispositions`, `allowed_unknown_ids`).

Minimal shape to start from (fields abbreviated; every array is strict — no extra keys):

```json
{
  "evidence_bundle": { "evidence_format": 2, "artifacts": [], "providers": [],
    "environments": [], "scenarios": [], "captures": [], "unknowns": [], "records": [] },
  "artifacts": [{ "artifact_id": "prism.v11.2.0",
    "artifact_sha256": "<64 hex>", "version": "11.2.0",
    "environment_sha256": "<64 hex>", "evidence_ids": ["ev_<64 hex>"] }],
  "surfaces": [{ "surface_id": "doc.pzfx.read",
    "family": "document-format", "artifact_id": "prism.v11.2.0",
    "occurrence_id": null, "location": "PrismXMLSchema.xml <Y> table",
    "authority": "observed", "dependency_surface_ids": [], "evidence_ids": ["ev_<64 hex>"] }],
  "owners": [], "claims": [], "verifier_contracts": [], "verifier_results": [],
  "residual_unknown_ids": [], "contradictions": [], "package_proofs": [],
  "boundaries": [{ "boundary_id": "replacement.reader",
    "title": "pzfx reader replacement", "required_surface_ids": ["doc.pzfx.read"],
    "required_claim_ids": ["claim.pzfx.roundtrip"],
    "required_package_proof_kinds": ["clean-install", "authority-independence"],
    "allowed_dispositions": [], "allowed_unknown_ids": [] }]
}
```

```powershell
# the request is one JSON document — keep it in a file, do not inline a placeholder
node $REA build-reconstruction-obligation-ledger 'D:\prism-work\ledger-request.json' --json
node $REA evaluate-reconstruction-coverage 'D:\prism-work\coverage.json' --json
```

`ledger-request.json` has exactly three required members — `evidence_bundle`, `reviewed_obligations`,
`manifest` (`bindings`, `contradictions`) — and the empty bundle is a valid integration check that
returns an `unknown` ledger with zero obligations. Absence of source Evidence never claims closure.

What "reconstruction coverage requires", precisely (from `docs/reconstruction-coverage.md`):

1. Every surface in the boundary's **effective scope** — its explicit IDs ∪ every required claim's
   surfaces ∪ every reachable dependency — must exist and pass ownership, path, distribution,
   disposition and authority-independence checks. Cycles are visited once; a missing reachable
   dependency reports `dependency-surface-missing` and keeps closure partial.
2. At least one record cited by the **newest** verifier observation must have authority comparable
   to the claim: `shipped-artifact` → observed/derived shipped-artifact; `controlled-replay` →
   observed controlled-replay; `live-observation` → observed controlled-replay or external-service;
   `external` → observed external-service. Inference anywhere in that chain returns `unknown`.
3. Package/build/clean-install/runtime-routing claims additionally need observed runtime evidence
   (`controlled-replay` or `external-service`), covering the boundary's artifact digests. All
   applicable package proofs participate; one failed applicable proof fails closure even if another
   passes.
4. No active contradictions on in-scope surfaces; no unallowed residual unknown head (latest
   revision wins); verifier results must be fresh (`max_age_ms`) and repeat
   (`minimum_repeats`) per their contract, and their `normalization_sha256` must not remove a
   required dimension.
5. Function claims reuse `compare_functions` evidence; visual claims reuse two
   `capture_web_screenshot` records plus `compare_web_screenshots` evidence and replay the PNG
   comparison at the recorded threshold — that is the mechanism for "the rebuilt chart/panel looks
   right".

For Prism specifically, a defensible first boundary is **`replacement.reader`** over the `.pzfx`
format (surfaces: element/attribute inventory, table-kind shapes, round-trip write, unknown-element
preservation), then **`replacement.webview-ui`** over the shipped React bundle (surfaces from module
graph + CDP captures), and only then anything touching `prism.exe` internals.

---

## 6. Windows caveats that will actually bite

**Runtime and install**
- Node must satisfy `^22.23.4 || ^24.22.1 || >=26.12.1`. `24.20.0` (currently on PATH) is refused by
  the launcher *and* by `engine-strict=true`. Do not fight it; swap the runtime.
- Always `npm.cmd`, never `npm`/`npm.ps1`, under PowerShell (ExecutionPolicy).
- `git` is absent: run installs with `HUSKY=0` and consider `--ignore-scripts`.
- `registry.npmjs.org` resets; pass `--registry=https://registry.npmmirror.com` explicitly so no
  global npm config is modified.
- Build with `npm run compile`. `npm run build`, `build:cached`, `test:prepare`, `check:*` and most
  `verify:*` scripts take the artifact lock through `run-exclusive` → native Job Object → fail
  without the addon.
- The addon cannot be built on Windows (Linux + MinGW-w64 only). Use the published tarball or WSL.
  Its manifest is version- and digest-pinned: a mismatched copy self-reports `failureStage: "artifact"`.

**Sandbox, policy, permissions**
- Windows may *refuse to load* a perfectly valid addon (Smart App Control / App Control for
  Business). That is `failureStage: "load"`; reinstalling cannot fix it. Ghidra/JADX stay
  unavailable; `rea setup` still works.
- Private-runtime creation can fail on filesystem/DACL/Job Object constraints
  (`failureStage: "self-test"`, `retryable: true`). The remediation names the exact constraint; a
  Ghidra/Java reinstall cannot fix it. A retry may succeed for self-test failures only — artifact and
  malformed-inspection failures are stable for the process lifetime.
- Ghidra under a sandboxed agent host: the child JVM's writes can be denied outside the allowed tree,
  surfacing as `java.io.FileNotFoundException: …\java_home.save (Access is denied)`. Set `TMP` and
  `TEMP` (in the shell *and* in the MCP registration) to a directory inside the allowed tree, with no
  dot-prefixed path element, restart REA, retry. `rea doctor` adds a `temp_directory` check on Windows
  — but it only proves REA can write there, not the JVM, so it can pass while startup fails.
- Run non-elevated with an ordinary user token; the package lane is verified that way.
- Filesystem admission for Ghidra rejects reparse points, SUBST aliases, UNC paths, alternate data
  streams and non-NTFS/ReFS volumes. Keep targets on a plain local volume (a mapped network drive or
  a SUBST'd path is refused) — `D:\Prism` and `D:\prism-work` are fine.
- Ghidra launch paths with quotes or `%` expansion are unsupported; avoid `%` in any path you pass.

**Time and size**
- Ghidra cold import is the long pole: 330 s provider startup deadline by default
  (`REA_GHIDRA_STARTUP_TIMEOUT_MS`); a constrained-host observation in the docs took ~434 s for a
  first function query and ~23 ms for the same-session repeat. Budget minutes per new target, and
  reuse snapshots (`--snapshot`) instead of reopening.
- `prism.exe` is ~104 MB with 10 sections: expect long first-time analysis and large bundles. Use
  `--detail summary --evidence_output`, then page with `inspect-analysis-view`.
- Static readers are bounded by design: PE imports 64 MiB read / 256 descriptors / 8192 functions by
  default (`max_file_bytes` to 512 MiB); CDP messages cap at 64 MiB; `-` stdin at 8 MiB.
- `rea mcp --http` serves one client at a time and runs until SIGINT/SIGTERM (exits 130/143, or 1 if
  cleanup fails). It does not exit when stdin closes.

**Paths and quoting**
- Absolute paths everywhere; quote every Windows path (this workspace has `大全` in it). The CLI
  resolves relative paths from the CWD; MCP requires absolute.
- `--filter-output`, `--format`, `--token-*` all validate before the command runs: a malformed format
  value exits nonzero even if the operation succeeded.
- `-` reads one UTF-8 JSON document from stdin; use a file for anything large.

**Do not**
- Do not run `npx rea-agents` inside the checkout.
- Do not put REA's outputs inside `D:\Prism` (evidence bundles land in `D:\prism-work`); REA never
  modifies targets, but keeping the install tree pristine keeps your hashes meaningful.
- Do not expect `capture-desktop-application`, `observe_native_ui`, `trace_native_ui_action`, GDB or
  Rizin debug sessions to work here. They are macOS/Linux capabilities with explicit refusals.

---

## 7. First commands, in order

```powershell
# 0. runtime
$env:PATH = 'D:\tools\node-v24.22.1-win-x64;' + $env:PATH
node -v                                                   # MUST be >=24.22.1 (or 22.23.4+, or >=26.12.1)

# 1. install + build the runtime from the checkout
Set-Location 'D:\skill大全\MCP\REA'
$env:HUSKY = '0'
npm.cmd ci --registry=https://registry.npmmirror.com --ignore-scripts
npm.cmd run compile

# 2. entry point + health
$REA = 'D:\skill大全\MCP\REA\scripts\rea.mjs'
node $REA --help
node $REA providers --json
node $REA doctor --json

# 3. first evidence, no external tools needed
$w = 'D:\prism-work'; New-Item -ItemType Directory -Force $w | Out-Null
node $REA inspect-desktop-application 'D:\Prism' --detail summary --evidence_output "$w\install.json" --json
node $REA inspect-pe-imports 'D:\Prism\prism.exe' --json > "$w\pe-imports.json"
node $REA inspect-pe-resources 'D:\Prism\prism.exe' --json > "$w\pe-resources.json"
node $REA inspect-managed-artifact 'D:\Prism\UILib.dll' --json > "$w\uil-identity.json"
node $REA inspect-managed-members 'D:\Prism\UILib.dll' --detail summary --evidence_output "$w\uil-members.json" --json > "$w\uil-summary.json"
node $REA inspect-managed-native-boundaries 'D:\Prism\BridgeCLR.dll' --json > "$w\bridge-boundaries.json"
node $REA analyze-javascript-application 'D:\Prism\isul\offlineBundle' --json > "$w\web-app.json"

# 4. optional: native controls (Ghidra P0), only after §1.5 Option A
$env:GHIDRA_INSTALL_DIR = 'C:\tools\ghidra_12.2_PUBLIC'
$env:JAVA_HOME          = 'C:\tools\jdk-25'
$env:TMP = $w; $env:TEMP = $w
node $REA doctor --provider ghidra --json
node $REA list-procedures 'D:\Prism\prism.exe' --provider ghidra --detail summary --evidence_output "$w\procs.json" --json
```

---

## Appendix A — Prism 11.2.0 target fingerprint (verified this session)

| File | Size | PE | CLI | Verdict |
| --- | --- | --- | --- | --- |
| `prism.exe` | 108,808,984 B | PE32+ x64, machine `0x8664`, 10 sections, characteristics `0x0822` | none | **native**, FileVersion 11.2.0, Company "GraphPad Software, LLC." |
| `Core.dll` | ~0.3 MB | PE32+ x64, 6 sections | none | **native** — the premise that it is a .NET assembly is wrong |
| `BridgeCLR.dll` | 5.5 MB | PE32+ x64, 7 sections | RVA `0xAEE30`, 72 B | **C++/CLI mixed-mode** (CorFlags `0x00000010`: ILONLY=0, native entry point) — the native↔CLR bridge |
| `UILib.dll` | ~0.31 MB | PE32 x86 (`0x014C`) | RVA `0x2008` | **IL-only AnyCPU** (CorFlags `0x00000001`), the WPF UI library, v11.2.0.346 |
| `en-US\UILib.resources.dll` | 0.61 MB | PE32 | yes | IL-only resources satellite |
| `Microsoft.Web.WebView2.Core.dll` / `.Wpf.dll` | 0.67 / 0.08 MB | PE | — | WebView2 WPF host |
| `WebView2Loader.dll` | 0.16 MB | PE32+ x64 | none | native loader |
| `PrismSearchPlugin64.dll` | 0.59 MB | PE32+ x64 | none | native plugin |

Other verified facts:

1. **PDB path** at file offset `0x4319D58`: `C:\Users\Administrator\Desktop\Prism\Prism_10.CI\x64\Release\Prism.pdb`
   → the internal project is `Prism_10`, built `Release|x64` on a CI agent, and the debug directory is
   intact. The matching `.pdb` is not shipped, so expect no local symbols beyond exports/imports;
   the path itself is still useful corroboration when matching functions across Prism versions.
2. UTF-16 strings inside `prism.exe`: `ScriptHelper` @ `0x1EB5370`, `PrismXMLSchema` @ `0x1E99248`
   → the macro helper and the XML schema are wired into the native app.
3. `D:\Prism\PrismXMLSchema.xml` — the published Prism XML schema (namespace
   `http://graphpad.com/prism/Prism.htm`; header text still says "Prism 9.0").
4. `D:\Prism\isul\offlineBundle\` — the WebView2 web app: `index.html` (title "Activate License",
   `_build.json` = version 0.0.1, build 790, commit `b66f903601ffa58ab6480edbe03a3bf81f66ae19`),
   `commons.<hash>.js` (0.89 MB), `index.<hash>.js`, `prism-browser-gateway.<hash>.js`,
   `gp-prism/{config,activation.config,resources,styles}.js|css`, Google Tag Manager, eruda console
   opt-in via `?show_console=yes`. ISUL hosts licence/account UI for `gp-prism`, `gn-prime`,
   `sg-snapgene` — so this is Prism's embedded *account/activation* surface, not the analysis GUI.
5. `D:\Prism\SampleScripts\*.pzc`, `ScriptHelper.rtf`, `Equations\*.pzt`, `SampleData\<kind>\*.pzfx`
   — macro scripts, helper docs, equation templates, XML project corpus.
6. `D:\Prism\isul\offlineBundle` is static-servable, so the JS family can read it with zero risk and
   zero runtime: that is the cheapest path into Prism's web UI logic.

## Appendix B — Evidence artifact map

| Artifact | Producer | Shape | Consumer |
| --- | --- | --- | --- |
| `install.json` | `inspect-desktop-application --detail summary` | summary + retained parent | `inspect-analysis-view` (`desktop-application` view: `files`/`candidates`/`components`/`next_probes`) |
| `pe-*.json` | `inspect-pe-*` | inline Evidence (path, SHA-256, ranges) | direct read / `compare-artifacts` |
| `uil-members.json` | `inspect-managed-members --detail summary` | summary + parent | paging, `import-managed-reconstruction`, `project-managed-application-graph` |
| `bridge-boundaries.json` | `inspect-managed-native-boundaries` | P/Invoke + ModuleRef rows | `verify-managed-native-boundaries` |
| `web-app.json` | `analyze-javascript-application` | application graph Evidence | `inspect-analysis-view`, `trace-application-feature` |
| `webview-page.json` | `inspect-web-page` | DOM/accessibility/scripts/network metadata | `compare-web-captures`, reconstruction claims |
| `webview-shot.json` | `capture-web-screenshot` | PNG artifact | `compare-web-screenshots`, visual claims |
| `procs.json` | `list-procedures --detail summary` | summary + parent | `match-native-functions`, `verify_reconstruction` |
| `match.json` | `match-native-functions` | match groups + byte sources | `compare-functions` on selected canonical addresses |
| `coverage.json` | author-ed | coverage workspace | `evaluate-reconstruction-coverage` |
| `ledger.json` | `build-reconstruction-obligation-ledger` | obligations + closure | review, repair, re-run |
