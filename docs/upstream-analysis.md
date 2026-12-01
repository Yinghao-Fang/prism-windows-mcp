# Upstream Analysis: `Prism-mcp` (Prism Native MCP) → Windows Port Specification

**Analysed source:** `D:\skill大全\MCP\Prism-mcp` (project name `prism-native-mcp`, version `0.1.0`, MIT)
**Analysis target for the port:** GraphPad Prism **11.2.0 (build 346)**, Windows x64, at `D:\Prism`
**Upstream pinned runtime:** GraphPad Prism **11.1.0 build 110218**, macOS, archive format **`1-6-1`**

---

## 0. Method, evidence standard, and the three facts that decide the port

### 0.1 How this document was produced

Every claim below is either (a) read directly from the upstream source with file:line
references, or (b) measured on this machine against `D:\Prism`. Claims that could not be
measured are marked **[UNVERIFIED]** and collected in §8 as risks. Nothing here was tested by
launching a licensed Prism session from this analysis; the live-execution evidence in §7.1
came from probe artefacts already present in the workspace.

### 0.2 The three decisive findings

These three findings, each verified on this machine, determine the entire shape of the port.
They are stated first because everything in §7 follows from them.

**Finding 1 — The Python code never writes a `.prism` archive during normal operation.**
Prism itself creates, mutates, recalculates and saves the document. The Python layer's job is
to (i) compose a *Prism script* (`.pzc` command text), (ii) hand that script to the Prism
application, (iii) watch for a terminal log line plus a nonce file, and (iv) re-open the
resulting archive read-only to *verify* it. There is exactly one exception — `analysis_settings.py`,
which performs a byte-level ZIP repack of one JSON member and then requires Prism to reopen and
recalculate (`analysis_settings.py:1-15`). Consequence: **porting is dominated by the dispatch
and verification transport, not by document serialisation.**

**Finding 2 — The Prism scripting language is the same language on Windows, and GraphPad
ships its reference card with the Windows installer.** `D:\Prism\ScriptHelper.rtf` enumerates
`Open`, `Save`, `Close`, `RecalcAll`, `GoTo`, `ClearTable`, `Import`, `DuplicateFamily`,
`SetSheetTitle`, `SetGraphTitle`, `SetAxisTitle`, `SetAxisLimits`, `ApplyColorScheme`,
`CreateLayout`, `ExportPDF/PNG/SVG/...`, `ExportTable`, `CreateLog`, `OpenOutput`,
`CloseOutput`, `WText`, `WVersion` — i.e. **every command the upstream backend emits**
(§3.10 has the exhaustive cross-check). Two extra commands exist on Windows only: `Exit`, and
the shell can launch a `.pzc` by file association.

**Finding 3 — The terminal evidence strings are byte-identical on Windows.** Upstream decides
"the script finished" by matching two exact trailing strings on Prism's log. Those literals are
present in `D:\Prism\prism.exe` as UTF-16LE, and were observed live in a probe log on this machine:

| Evidence | Where | Exact value |
| --- | --- | --- |
| Success tail | `prism.exe` UTF-16LE literal pool | `COMPLETE! No Errors.` |
| Failure tail | `prism.exe` UTF-16LE literal pool | `PROBLEM! Not completed because of error.` |
| Error dialog title | `prism.exe` UTF-16LE, ×2 occurrences | `GraphPad Prism Script` |
| Dialog status text | `prism.exe` UTF-16LE | `Prism Script Running` |
| Paused state | `prism.exe` UTF-16LE | `PAUSED. Click "Run" to continue!` |
| Error-dialog body prefix | `prism.exe` UTF-16LE | `File: ` |
| Live failure sample | `…\prism-windows-mcp\.analysis\probe\probe.log` | `\tOpen output file Failed!\r\nPROBLEM! Not completed because of error.\r\n` |

The completion-evidence contract therefore **survives the port unchanged**, with one cosmetic
difference: Windows log files use CRLF. Upstream already tolerates this because the comparison is
`logtext.rstrip().endswith(...)` (`runtime.py:260`, `runtime.py:283`) and `decode_log` is
line-ending agnostic.

### 0.3 Archive-format compatibility, measured

Read-only inspection of GraphPad's own installed Windows samples (all written by
Prism **10.5.0.757 / 11.0.0.71 / 11.1.0.224 on Windows**):

| Sample | `formatVersion` | classic graph binary header | graph sheet class |
| --- | --- | --- | --- |
| `Gene Expression.prismt` | `1-6-1` | *(MVGraph, opaque)* | `GraphSheet` |
| `Wine.prismt` | `1-6-1` | `PCFFGRA4` ×3 | `FENGraphSheet` + `GraphSheet` |
| `MV- Paired t test.prismt` | `1-6-1` | `PCFFGRA4` | `FENGraphSheet` |
| `MV- Effect Sizes for ANOVA.prismt` | `1-6-1` | `PCFFGRA4` | `FENGraphSheet` |
| `MV- Extract and Rearrange.prismt` | `1-6-1` | `PCFFGRA4` ×2 | `FENGraphSheet` |
| `MV- Simple Nonlinear Regression.prismt` | `1-6-1` | `PCFFGRA4` | `FENGraphSheet` |
| `MV- Simple survival (Kaplan-Meier).prismt` | `1-6-1` | `PCFFGRA4` | `FENGraphSheet` |
| `Hierarchical Clustering (Cities).prismt` | `1-6-1` | `PCFFGRA4` + opaque | both |

Two conclusions:

1. **`formatVersion` `1-6-1` is produced by Windows Prism too** — `archive.py:23`
   (`SUPPORTED_FORMAT_VERSIONS = frozenset({"1-6-1"})`) needs no change.
2. **`PCFFGRA4` is the cross-platform magic for classic FEN graph payloads** — the same magic
   upstream asserts at `archive.py:480` and requires at `backend.py:751`. The opaque binary
   blobs are platform-portable containers; both platforms write and read `PCFFGRA4`.

The one metadata field that differs is the author block. Windows writes `"platform": "Win"`;
macOS writes `"platform": "Mac"`. This is a **hard blocker for one module** and is flagged in
§3.16 and §7.4.

```json
"createdBy":  {"name":"Prism","user":"vadim","version":"10.5.0.757","platform":"Win"}
"modifiedBy": {"name":"Prism","user":"Alex","version":"11.1.0.224","platform":"Win"}
```

Note also that `.pzfx` and `.pzt` files on this install are **not** ZIP archives ("找不到中央目录
结尾记录" — no end-of-central-directory record). `.prism`, `.prismt` are ZIP. Do not assume
`.pzt` is readable by the archive layer.

---

## 1. Repository map

Line counts are `Get-Content | Measure-Object -Line` on the working tree.

| Path | Bytes | Lines | Role | Port class |
| --- | ---: | ---: | --- | --- |
| `README.md` | 10 801 | 229 | Product scope, install, workflow, limits | doc |
| `AGENTS.md` | 826 | 15 | Agent-facing integrity rules | doc |
| `SECURITY.md` | 749 | — | Disclosure policy | doc |
| `CONTRIBUTING.md` | 816 | — | Contribution rules | doc |
| `THIRD_PARTY_NOTICES.md` | 1 308 | — | Dependency licences | doc |
| `pyproject.toml` | 731 | 31 | Deps, entry points, hatchling build | rewrite |
| `bin/prism-mcp` | 328 | — | Checkout-relative launcher shell script | rewrite |
| `docs/CAPABILITIES.md` | 2 279 | 21 | Supported-scope matrix | rewrite |
| `docs/OPERATIONS.md` | 2 086 | 35 | Lock/quarantine/recovery contract | rewrite |
| `docs/VERIFICATION.md` | 2 697 | 48 | Dated native-acceptance record | rewrite |
| `src/prism_mcp/__init__.py` | 53 | 3 | Version string | verbatim |
| `src/prism_mcp/server.py` | 13 519 | 233 | MCP tool definitions, stdio transport | small edits |
| `src/prism_mcp/cli.py` | 1 058 | 30 | Diagnostic CLI | verbatim |
| `src/prism_mcp/errors.py` | 358 | 10 | `PrismError` | **verbatim** |
| `src/prism_mcp/models.py` | 9 574 | 238 | Pydantic input schemas | **verbatim** |
| `src/prism_mcp/analysis_settings.py` | 20 267 | 378 | Only archive-writing module (offline repack) | edits |
| `src/prism_mcp/archive.py` | 31 203 | 574 | Read-only archive inspection + validation | **verbatim** |
| `src/prism_mcp/backend.py` | 81 274 | 1 163 | Semantic operations, verification, publication | mostly verbatim |
| `src/prism_mcp/runtime.py` | 35 864 | 607 | Operation lock, dispatch, evidence, recovery | reimplement |
| `src/prism_mcp/native_ui.py` | 51 065 | 926 | Accessibility / Quartz / Vision adapters | **mac-only** |
| `src/prism_mcp/native_style.py` | 29 642 | 506 | Graph-formatting + layout-composition UI flows | **mac-only** |
| `src/prism_mcp/placement.py` | 10 453 | 201 | Display identity + window placement policy | **mac-only** |
| `src/prism_mcp/templates/column_violin_summary.prism` | 16 357 | — | Bundled seed archive (40 members) | regenerate |
| `tests/*.py` | 334 324 | 5 153 | 18 modules, ~250 test functions | split |
| `experiments/mcp_analysis_differential.py` | 34 728 | — | Manual native differential runner | defer |
| `experiments/mcp_failure_acceptance.py` | 38 553 | — | Manual failure/recovery runner | defer |
| `uv.lock` | 94 452 | — | Locked resolution | regenerate |

Totals: **4 700 lines of `src`, 5 153 lines of tests.**

### 1.1 Dependency spine (import direction, strictly acyclic)

```
errors.py            ← no internal imports
models.py            ← no internal imports
archive.py           ← stdlib only
analysis_settings.py ← archive, errors
runtime.py           ← errors
placement.py         ← runtime, errors        [mac-only]
native_ui.py         ← runtime, errors        [mac-only]
native_style.py      ← native_ui, runtime, errors   [mac-only]
backend.py           ← analysis_settings, archive, errors, models, runtime,
                       + lazy: native_style, native_ui     (importlib, backend.py:52-61)
server.py            ← analysis_settings, backend, errors, models
cli.py              ← backend, errors
```

Note `backend.py:52-61`: native adapters are resolved lazily through
`_native_graph_adapter(name)` so that **inspection and transport remain usable when the UI
adapters are absent**. That is the hook the Windows port should reuse — it is what makes a
headless-first Windows port possible.

---

## 2. MCP surface

### 2.1 Server identity and transport

```python
# server.py:15-22
mcp = MCPServer('Prism Native', version='0.1.0', instructions=(
    'Control local Prism 11.1 using native observation tables, linked violin graphs, '
    'descriptive analyses and layouts. Call prism_capabilities first. Use absolute paths '
    'and UUIDs from prism_inspect. Never substitute plotted coordinates for observations. '
    'Mutations are serialized and refuse unsaved changes. Creation and export require '
    'fresh destinations. Preserve run IDs; completion requires native log and fresh token. '
    'New families currently use a verified native two-group seed. No network or LLM backend.'))
backend = Backend()
```

* Transport: `mcp.run(transport='stdio')` (`server.py:228-229`). One process, one client, no
  HTTP listener, no authentication layer, no network egress.
* SDK: `mcp==2.1.1` (`pyproject.toml:9`), protocol surface `MCPServer` + `types.CallToolResult`.
* Entry points (`pyproject.toml:19-21`): `prism-mcp → prism_mcp.server:main`,
  `prism-native → prism_mcp.cli:main`.
* **Every tool returns a fully-formed `types.CallToolResult`** rather than a plain dict, so the
  SDK does no automatic wrapping. `structured_content` and the text content are the same JSON
  object.

### 2.2 Result envelope

```python
# server.py:28-36
def invoke(fn, *args, **kwargs) -> types.CallToolResult:
    try:
        payload = fn(*args, **kwargs)
        error = False
    except PrismError as exc:
        payload = {'ok': False, 'error': exc.as_dict()}
        error = True
    return types.CallToolResult(
        content=[types.TextContent(type='text',
                                   text=json.dumps(payload, ensure_ascii=False, allow_nan=False))],
        structured_content=payload, is_error=error)
```

```python
# errors.py:3-10
class PrismError(RuntimeError):
    def __init__(self, code: str, message: str, **details):
        super().__init__(message)
        self.code = code
        self.details = details
    def as_dict(self):
        return {"code": self.code, "message": str(self), "details": self.details}
```

Success shape (from `Backend._perform`, `backend.py:188`):

```json
{ "ok": true, "run_id": "<32 hex>", ...operation-specific keys... }
```

Failure shape:

```json
{ "ok": false,
  "error": { "code": "STALE_NATIVE_RESULTS",
             "message": "Native counts, mean or median do not agree with saved observations.",
             "details": { "dataset_id": "…", "run_id": "…", "checkpoint": "…" } } }
```

Contract notes that a Windows port must preserve:

* `allow_nan=False` — **no NaN/Inf may reach the wire**. Every numeric guard upstream exists
  partly to satisfy this.
* `PrismError` is the *only* caught exception. A `pydantic.ValidationError` raised during
  argument binding escapes to the SDK, which reports it as a protocol-level validation error,
  not as a `PrismError`. `backend.py:195` converts any other exception to
  `PrismError('OPERATION_FAILED', str(exc))`.
* Tool annotations are three frozen constants (`server.py:23-25`):

| Constant | `read_only_hint` | `destructive_hint` | `open_world_hint` |
| --- | --- | --- | --- |
| `READ` | `true` | `false` | `false` |
| `WRITE` | `false` | `false` | `false` |
| `REPLACE` | `false` | `true` | `false` |

`REPLACE` is used by exactly one tool: `prism_compose_overlay_layout`.

### 2.3 Tool inventory (27 tools)

`R` = READ, `W` = WRITE, `X` = REPLACE. `rid` = `request_id: str | None = None`.
`sha` = `expected_sha256: str | None = None`. All parameters are **required positional-or-keyword
unless a default is shown**.

| # | Tool | Ann. | Signature (exact) | server.py |
| --- | --- | --- | --- | --- |
| 1 | `prism_capabilities` | R | `()` | 39-46 |
| 2 | `prism_discover` | R | `(directory: str \| None = None)` | 49-52 |
| 3 | `prism_inspect` | R | `(path: str, include_values: bool = False)` | 55-58 |
| 4 | `prism_read_table` | R | `(path: str, table_id: str)` | 61-64 |
| 5 | `prism_read_analysis` | R | `(path: str, analysis_id: str)` | 67-70 |
| 6 | `prism_configure_analysis` | W | `(path: str, analysis_id: str, settings: DescriptiveSettings, sha, rid)` | 73-77 |
| 7 | `prism_create_document` | W | `(path: str, tables: list[TableInput], layout: bool = True, rid)` | 80-84 |
| 8 | `prism_update_table` | W | `(path: str, table_id: str, table: TableInput, sha, rid)` | 87-91 |
| 9 | `prism_format_graph` | W | `(path: str, graph_id: str, formatting: GraphFormat, rid)` | 94-98 |
| 10 | `prism_export` | W | `(path: str, output_directory: str, formats: list[Literal['pdf','svg','png']] = ['pdf','svg'], rid)` | 101-105 |
| 11 | `prism_open_document` | W | `(path: str, rid)` | 108-111 |
| 12 | `prism_save_document` | W | `(path: str, save_as: str \| None = None, rid)` | 114-117 |
| 13 | `prism_close_document` | W | `(path: str, rid)` | 120-123 |
| 14 | `prism_operation_status` | R | `(run_id: str)` | 126-129 |
| 15 | `prism_request_cancellation` | W | `(run_id: str)` | 132-141 |
| 16 | `prism_recover` | W | `()` | 144-147 |
| 17 | `prism_add_table` | W | `(path: str, table: TableInput, rid)` | 150-153 |
| 18 | `prism_create_layout` | W | `(path: str, graph_ids: list[str], layout: LayoutInput, rid)` | 156-160 |
| 19 | `prism_recalculate` | W | `(path: str, rid)` | 163-166 |
| 20 | `prism_export_table` | W | `(path: str, table_id: str, output_path: str, rid)` | 169-173 |
| 21 | `prism_format_native_graph` | W | `(path: str, graph_id: str, style: NativeGraphStyle, sha, rid)` | 176-180 |
| 22 | `prism_create_graph` | W | `(path: str, table_id: str, title: str, kind: Literal['median_iqr'] = 'median_iqr', formatting: GraphFormat \| None = None, style: NativeGraphStyle \| None = None, sha, rid)` | 183-188 |
| 23 | `prism_place_graph` | W | `(path: str, layout_id: str, graph_id: str, x_inches: float, y_inches: float, scale_percent: int = 100, sha, rid)` | 191-196 |
| 24 | `prism_align_layout` | W | `(path: str, layout_id: str, axes: list[Literal['x','y']] \| None = None, sha, rid)` | 199-203 |
| 25 | `prism_compose_overlay_layout` | **X** | `(path: str, layout_id: str, panels: Annotated[list[NativeOverlayPanel], Field(min_length=2, max_length=2)], sha, rid)` | 206-211 |
| 26 | `prism_resize_object` | W | `(path: str, object_id: str, kind: Literal['graph','layout'], width_inches: float, scale_text: bool = True, rid)` | 214-218 |
| 27 | `prism_annotate_layout` | W | `(path: str, layout_id: str, annotation: AnnotationInput, rid)` | 221-225 |

### 2.4 Full argument schemas

All input models share, from `models.py:11-12`:

```python
class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
```

`extra="forbid"` → **unknown keys are rejected**, and `strict=True` → **`"1"` is not `1`**,
`true` is not `1`. Any Windows port must keep these unchanged; the tests assert sub-resolution
and bool/number separation behaviours that depend on `strict`.

Text guard applied to every human string (`models.py:15-20`):

```python
def safe_text(value: str) -> str:
    if any(c in value for c in ('"', '\r', '\n', '\x00')):
        raise ValueError('Text must be one line and cannot contain double quotes or NUL.')
    if len(value) > 256:
        raise ValueError('Text is limited to 256 characters.')
    return value
```

> **Port note.** `safe_text` bans `"` because strings are interpolated into a double-quoted
> Prism-script argument. It does **not** ban `\`, `%`, `:`, `/` — the Windows path separator is
> therefore *already* permitted in `name`/`units`/titles. The `%` ban is absent here but is
> handled later by `runtime.quote()` (§4.4).

#### `GraphFormat` (`models.py:54-75`)

| Field | Type | Default | Constraint |
| --- | --- | --- | --- |
| `title` | `str \| None` | `None` | `safe_text` |
| `x_title` | `str \| None` | `None` | `safe_text` |
| `y_title` | `str \| None` | `None` | `safe_text` |
| `y_min` | `float \| None` | `None` | finite |
| `y_max` | `float \| None` | `None` | finite |
| `y_interval` | `float \| None` | `None` | `gt=0`, finite |
| `color_scheme` | `str \| None` | `None` | `safe_text` |

Model validator `axis_range` (`models.py:68-75`) rejects non-finite values and
`y_min >= y_max` → `"y_min must be less than y_max."`.

#### `ColumnInput` (`models.py:23-51`)

| Field | Type | Default | Constraint |
| --- | --- | --- | --- |
| `label` | `str` | — | `min_length=1, max_length=128`, `safe_text` |
| `values` | `list[float \| None]` | — | `min_length=1, max_length=500000` |
| `study_ids` | `list[str \| None] \| None` | `None` | must match `values` length |

`numeric_observations` (`models.py:30-45`) — the precision contract:

```python
if isinstance(x, bool) or not isinstance(x, (int, float)):
    raise ValueError('Only finite numeric measurements or null missing values are accepted.')
converted = float(x)
if not math.isfinite(converted) or converted != x:
    raise ValueError('Observation cannot be represented without loss as a finite number.')
```

`converted != x` is the *lossless round-trip* test: a 19-digit integer that collapses in float64
is rejected rather than silently rounded. This is why `PrismError`/`ValueError` texts mention
representation loss, and it is why `test_backend_safety.py::test_integer_precision_cannot_be_lost_during_input_coercion`
exists.

#### `TableInput` (`models.py:78-96`)

| Field | Type | Default | Constraint |
| --- | --- | --- | --- |
| `name` | `str` | — | `min_length=1, max_length=128`, `safe_text` |
| `units` | `str` | `'min'` | `max_length=32`, `safe_text` |
| `columns` | `list[ColumnInput]` | — | **`min_length=2, max_length=2`** |
| `graph` | `GraphFormat` | `GraphFormat()` | — |
| `measurement_resolution` | `float \| None` | `None` | `gt=0`, finite |

Model validator `distinct_groups` (`models.py:88-96`) enforces, in order:
finite resolution; distinct labels (`"Group labels must be distinct."`); and

```python
if any(sum(v is not None for v in c.values) < 3 for c in self.columns):
    raise ValueError('A verified violin family requires at least three observations per group.')
```

**Hard invariant: exactly two columns, each with ≥3 non-null observations.**

#### `LayoutInput` (`models.py:99-104`)

| Field | Type | Default | Constraint |
| --- | --- | --- | --- |
| `title` | `str` | `'Layout'` | `safe_text` |
| `rows` | `int` | `1` | `ge=1, le=8` |
| `columns` | `int` | `2` | `ge=1, le=8` |
| `orientation` | `Literal['portrait','landscape']` | `'landscape'` | — |

#### `AnnotationInput` (`models.py:107-132`)

| Field | Type | Default | Constraint |
| --- | --- | --- | --- |
| `text` | `str` | — | `min_length=1, max_length=200`, `safe_text` |
| `x_inches` | `float` | — | `ge=0, le=30` |
| `y_inches` | `float` | — | `ge=0, le=30` |
| `font_size` | `float` | `6` | `ge=4, le=72`, **half-point increments**, finite |
| `color` | `str` | `'#444444'` | `^#[0-9a-fA-F]{6}$` |
| `bold` | `bool` | `False` | — |
| `italic` | `bool` | `False` | — |
| `horizontal_anchor` | `Literal['left','center','right']` | `'left'` | — |

`finite_font` (`models.py:125-132`) rejects `font_size * 2` non-integral →
`"Text font size must use half-point increments."`.

#### `NativeGraphStyle` (`models.py:135-166`)

Defaults encode 37 mm × 62 mm at 25.4 mm/inch.

| Field | Type | Default | Constraint |
| --- | --- | --- | --- |
| `kind` | `Literal['violin','median_iqr']` | — | required |
| `width_inches` | `float` | `37 / 25.4` ≈ 1.4567 | `ge=.1, le=20`, finite |
| `height_inches` | `float` | `62 / 25.4` ≈ 2.4409 | `ge=.1, le=20`, finite |
| `colors` | `list[str]` | `['#5B2D90', '#4A4A4A']` | exactly 2, `#RRGGBB` |
| `fills` | `list[str]` | `['#E1D9EB', '#E6E6E6']` | exactly 2, `#RRGGBB` |
| `point_opacity` | `float` | `.5` | `ge=0, le=1` |
| `point_size` | `float` | `2` | `ge=.1, le=100` |
| `median_size` | `float` | `4` | `ge=.1, le=100` |
| `axis_font_size` | `int` | `6` | `ge=1, le=200` |
| `title_font_size` | `int` | `6` | `ge=1, le=200` |
| `y_title_font_size` | `int` | `7` | `ge=1, le=200` |
| `y_tick_origin` | `float \| None` | `None` | finite |
| `show_title` | `bool` | `True` | — |
| `truncate` | `bool` | `True` | — |
| `smoothing` | `Literal['Light','Medium','High']` | `'High'` | — |

#### `NativeGraphCreation` (`models.py:169-181`)

`title` (`1..128`, `safe_text`), `kind` (`Literal['median_iqr'] = 'median_iqr'`),
`formatting` (`GraphFormat = GraphFormat()`), `style` (`NativeGraphStyle | None = None`).
Validator: `style.kind` must equal `kind` → `"The style kind must match the requested new graph kind."`

#### `NativeGraphPlacement` (`models.py:184-187`)

`x_inches` `ge=0, le=30`; `y_inches` `ge=0, le=30`; `scale_percent` `int`, `ge=1, le=1000`, default `100`.

#### `NativeOverlayPanel` (`models.py:190-214`) — extends `NativeGraphPlacement`

`violin_id: str`, `summary_id: str` (both must be **canonical** UUIDs: `str(uuid.UUID(v)) == v.lower()`),
`selection_label: str` (`4..200`; `safe_text`; and `len(strip()) >= 4`).

#### `NativeOverlayComposition` (`models.py:217-227`)

`panels: min_length=2, max_length=2`; validator requires **four distinct graphs** across both panels
(`"Overlay composition requires four distinct native graphs."`) and **two distinct case-folded
selection labels** (`"Overlay panels require distinct visible selection headers."`).

#### `NativeLayoutAlignment` (`models.py:230-238`)

`axes: list[Literal['x','y']]` default `['x','y']`, `min_length=1, max_length=2`, entries distinct.

#### `DescriptiveSettings` (`analysis_settings.py:48-78`)

```python
model_config = ConfigDict(extra='forbid', strict=True, frozen=True)
mean_ci: StrictBool | None = None
sum: StrictBool | None = None
coefficient_of_variation: StrictBool | None = None
confidence_level: Literal[90.0, 95.0] | None = None
significant_digit_count: Literal[6, 10] | None = None
```

* `confidence_number` accepts only the JSON numbers `90` or `95`, normalising to `float`
  (`analysis_settings.py:58-63`).
* `digit_integer` requires a JSON **integer** — bool and float rejected (`:65-70`).
* `nonempty_scalars` (`:72-78`) requires at least one field set and **rejects explicit `null`**
  (`"Omit unchanged settings; explicit null is unsupported."`).

Semantic pointers the settings map onto (`analysis_settings.py:81-87`):

```python
_POINTERS = {
    'mean_ci':                  '/content/calc/meanCI',
    'sum':                      '/content/calc/sum',
    'coefficient_of_variation': '/content/calc/coefficientOfVariation',
    'confidence_level':         '/content/options/confidenceLevel',
    'significant_digit_count':  '/content/output/significantDigitCount',
}
```

### 2.5 Return shapes per tool

Every mutating tool's return is `_perform`'s envelope plus the tool's own keys. The keys below
are the *documented/observed* ones; `backend.py` line numbers point at the construction site.

| Tool | Additional return keys |
| --- | --- |
| `prism_capabilities` | `application`, `control`, `transport`, `sdk`, `configured`, `connected`, `live_verified`, `template`, `supported`, `experimental`, `limits`, `color_schemes`, `state_directory` (`backend.py:98-141`; `connected` overridden at `server.py:44`) |
| `prism_discover` | `windows[]`, `documents[]` — each `{path, sha256, table_count, graph_count, layout_count}` or `{path, error}`; hard cap 100 files (`backend.py:158`) |
| `prism_inspect` | `{path, sha256, format_version, prism_version, tables[], graphs[], analyses[], layouts[], relationships_valid, warnings[], member_count}` (`archive.py:544`) |
| `prism_read_table` | one `tables[]` element (`backend.py:45-49`) |
| `prism_read_analysis` | one `analyses[]` element |
| `prism_create_document` | `document`, `native_summary_verification[]`, `observation_precision[]` |
| `prism_update_table` | same two |
| `prism_format_graph` | `document`, `native_summary_verification[]` |
| `prism_export` | `exports[{path,sha256,bytes}]`, `source_sha256`, `fresh_output_directory` |
| `prism_open_document` | `document`, `window` |
| `prism_save_document` | save-in-place: `document`, `native_summary_verification[]`, `saved_current_native_state`, `prior_disk_sha256`, `window[]`; Save-As: + `save_as_source_sha256`, `source_preserved`, `source_window_was_open` |
| `prism_close_document` | `path`, `closed`, `already_closed` |
| `prism_operation_status` | the raw `operation.json` document |
| `prism_request_cancellation` | `{run_id, cancelled:false, status}` if already terminal; else `{run_id, cancel_requested:true, native_interruption_guaranteed:false}` |
| `prism_recover` | `{ok, recovery_id, created_at, status, quarantine_cleared, record_path, run_id?, evidence?, native_outcome?}` |
| `prism_add_table` | `document`, `native_summary_verification[]`, `added_table_id`, `observation_precision[]`, `created_graph_ids[]`, `created_analysis_ids[]` |
| `prism_create_layout` | `document`, `native_summary_verification[]`, `created_layout`, `placement{rows,columns,alignment:'native grid'}` |
| `prism_recalculate` | `document`, `native_summary_verification[]` |
| `prism_export_table` | `path`, `sha256`, `table_id`, `source_sha256`, `adapter:'exact_saved_native_csv'`, `precision` |
| `prism_format_native_graph` | `document`, `native_summary_verification[]`, `formatted_graph_id`, `requested_style`, `native_graph_style`, `native_style_verification` |
| `prism_create_graph` | `document`, `native_summary_verification[]`, `created_graph`, `requested_kind`, `native_graph_creation`, `native_graph_style`, `native_graph_verification` |
| `prism_place_graph` | `document`, `native_summary_verification[]`, `layout`, `placed_graph_id`, `requested_placement`, `native_graph_placement`, `native_placement_verification` |
| `prism_align_layout` | `document`, `native_summary_verification[]`, `aligned_layout_id`, `requested_axes`, `native_layout_alignment`, `native_alignment_verification` |
| `prism_compose_overlay_layout` | `document`, `native_summary_verification[]`, `layout`, `requested_panels`, `native_overlay_composition`, `replaced_layout_contents:true`, `native_overlay_verification` |
| `prism_resize_object` | `document`, `native_summary_verification[]`, `native_resize` |
| `prism_annotate_layout` | `document`, `native_summary_verification[]`, `native_annotation`, `annotation_semantics` |

Two verification blocks recur and are part of the contract:

```python
# backend.py:713-716
'native_settings_verification': {
    'parameters_roundtrip_verified': True,
    'original_observations_unchanged': True,
    'object_identities_and_bindings_preserved': True,
    'descriptive_results': checks,               # per-dataset n/mean/median verification
    'displayed_significant_digits_verified': False,
    'limitations': ['Exact t-based mean CI endpoints and displayed significant digits require '
                    'separate native differential verification.']}
```

```python
# backend.py:860-862 (format_native_graph)
'native_style_verification': {
    'original_observations_unchanged': True,
    'object_identities_and_bindings_preserved': True,
    'saved_appearance_decoded': False,
    'acceptance_status': 'native_controls_and_bindings_verified_visual_review_required'}
```

The recurring `saved_*_decoded: False` / `acceptance_status` keys are deliberate honesty markers —
the tool verifies the *archive JSON* and *reports* what it did not decode. Preserve them verbatim.

### 2.6 Capability self-description (`prism_capabilities`)

`backend.py:85-141` returns a large literal. The load-bearing pieces:

```python
'supported': {'document_format': '1-6-1',
              'graph_types': ['column_violin_with_points', 'column_median_iqr'],
              'analyses': ['DESCRIPTIVE_STATISTICS'], 'group_count': 2,
              'layout': 'native grid and two-panel violin/median-IQR overlays with linked graphs',
              'annotations': 'editable native static text; labels require separate updates after data changes',
              'graph_formatting': ['title', 'axis_titles', 'y_limits', 'y_interval', 'color_scheme'],
              'export': ['pdf', 'svg', 'png'],
              'cancellation': 'before native dispatch; timeout quarantines subsequent mutations'}
```

Three sub-blocks carry per-tool acceptance status, which a Windows port must **re-derive rather
than copy**:

```python
'experimental': {'analysis_configuration': {...
        'status': 'native_differential_verified_on_pinned_build',
        'offline_adapter_status': ADAPTER_STATUS,          # 'file_edit_requires_native_recalculation'
        'confidence_level': [90, 95], 'significant_digit_count': [6, 10]},
    'native_graph_controls': {...
        'verified_mcp_tools': ['prism_format_native_graph', 'prism_create_graph'],
        'component_verified_tools_requiring_standalone_acceptance':
            ['prism_place_graph', 'prism_align_layout'],
        'creation_kinds': ['median_iqr'], 'style_kinds': ['violin', 'median_iqr']},
    'native_overlay_composition': {...
        'status': 'native_data_driven_acceptance_verified_visual_review_required'}}
```

`application` comes from `application_info()` and `control` from `windows()`; colour schemes are
read from the macOS bundle (`backend.py:94-97`):

```python
plist = Path(app['path']) / 'Contents/Resources/ColorSchemes/ColorSchemeIdentifiers.plist'
```

> **Port note.** No `ColorSchemeIdentifiers.plist` exists anywhere under `D:\Prism` (verified by
> recursive search). The Windows equivalent must be discovered or the list hard-coded from
> `ApplyColorScheme`'s accepted names. See §7.6 R7.

`_configured()` (`backend.py:143-150`) — a heuristic that reads `~/.codex/config.toml` and looks
for an MCP server entry mentioning "prism". Keep or replace with a no-op on Windows; it is
advisory only and safely returns `False` on any `OSError`/`ValueError`.

### 2.7 CLI (`cli.py`, 30 lines)

```python
sub.add_parser('capabilities')
inspect = sub.add_parser('inspect'); inspect.add_argument('path'); inspect.add_argument('--values', action='store_true')
status = sub.add_parser('status');  status.add_argument('run_id')
```

| Invocation | Behaviour |
| --- | --- |
| `prism-native capabilities` | `Backend().capabilities()`, pretty-printed JSON (`indent=2`) |
| `prism-native inspect <path> [--values]` | `project(path, include_values=args.values)` |
| `prism-native status <run_id>` | `Backend().runtime.status(run_id)` |
| `prism-native --help` | argparse help |

Exit codes: `0` success; `1` on `PrismError`, with the error object printed to **stderr**:

```python
print(json.dumps({'ok': False, 'error': exc.as_dict()}), file=sys.stderr); sys.exit(1)
```

Both streams use `ensure_ascii=False, allow_nan=False`. Note the CLI prints to stdout with
`indent=2` while MCP emits compact JSON — same data, different formatting. Also note **the CLI
exposes no mutating subcommand**; it is diagnostics and inspection only.

`bin/prism-mcp` is a 328-byte POSIX shell launcher resolving the checkout from its own location
(`README.md:94-95`). Windows replacement should be a `.cmd` or a console-script entry.

---

## 3. Document / archive layer

### 3.1 The write path is a script, not a serialiser

This is the single most important structural fact and it is stated at `runtime.py:1-5`:

```python
"""Direct local Apple Events and Prism script execution, with operation evidence.

No dependency on agent-conversation tools. Prism itself imports, calculates,
duplicates native families, formats, saves and exports the scientific objects.
"""
```

The `.prism` archive is a **ZIP container that Prism writes**. The MCP server's contribution is
a text script (`.pzc`) which Prism executes; every structural mutation —
create table, import observations, duplicate a family, recalculate, create a layout, export —
is a Prism *command*. The server then opens the resulting ZIP read-only and asserts the
post-conditions.

`archive.py:1-6` states the read side's limits explicitly:

```python
"""Read and verify saved Prism 11 archives without modifying their contents.

Only the JSON/CSV structures observed in current-format fixtures are interpreted.
Graph and layout binary payloads remain opaque. A successful read is structural
verification of a saved snapshot, not evidence that Prism opened or recalculated it.
"""
```

There is exactly one exception, `analysis_settings.py` (see §3.16), which rewrites a single JSON
member's scalar tokens inside the ZIP and then requires Prism to reopen, recalculate and save.

**Port implication:** the entire archive layer is format-level and platform-neutral. What must be
replaced on Windows is the *transport that makes Prism execute the script*, plus the *window
enumeration used for dirty-state checks and post-UI cleanup*.

### 3.2 Archive physical layout — the bundled seed, member by member

`TEMPLATE = Path(__file__).parent / 'templates/column_violin_summary.prism'` (`backend.py:27`).
The seed is a **ZIP archive with 40 entries** (16 directory entries + 24 files):

| Member | Bytes | Content |
| --- | ---: | --- |
| `document.json` | 2 399 | root document manifest |
| `data/sheets/3514B9CE-3E16-45F5-9B53-8E34A78AC2D0/sheet.json` | 927 | source observation sheet ("observations") |
| `data/sheets/062969B8-5889-4782-B22C-D27A31F1F2FE/sheet.json` | 1 242 | analysis result-view data sheet |
| `data/tables/DD3D56E6-7B90-4A57-828E-B1427B3E6151/content.json` | 144 | source table dimensions |
| `data/tables/DD3D56E6-7B90-4A57-828E-B1427B3E6151/data.csv` | 64 | source observations |
| `data/tables/DD3D56E6-7B90-4A57-828E-B1427B3E6151/data.dt` | 32 | opaque table blob |
| `data/tables/0AE2E545-03A6-4D9C-A13F-914EE8557738/content.json` | 145 | results table dimensions |
| `data/tables/0AE2E545-03A6-4D9C-A13F-914EE8557738/data.csv` | 342 | descriptive results text |
| `data/tables/0AE2E545-03A6-4D9C-A13F-914EE8557738/data.dt` | 32 | opaque table blob |
| `data/sets/9F686DC1-723D-48FC-9B71-65A083E20802.json` | 446 | group A dataset |
| `data/sets/349BB870-7187-40AF-BB2D-AD67D88B1490.json` | 445 | group B dataset |
| `data/sets/DA5A5B6C-AAC5-4818-9940-26A118ACE7AF.json` | 424 | results/other dataset (`text`, `DS_ATTR_RT`) |
| `data/sets/12E03500-30AE-4E85-8013-2D22BFB3B8CA.json` | 444 | results/other dataset |
| `data/sets/BCEE1246-A73E-4E84-8D13-BD9BC9F9600D.json` | 444 | results/other dataset |
| `analyses/F1BF7491-BD10-4B54-99A6-40CE87D7DC6A/sheet.json` | 866 | descriptive analysis sheet |
| `analyses/F1BF7491-BD10-4B54-99A6-40CE87D7DC6A/parameters.json` | 840 | analysis settings |
| `analyses/F1BF7491-BD10-4B54-99A6-40CE87D7DC6A/results.json` | 2 634 | native results |
| `analyses/F1BF7491-BD10-4B54-99A6-40CE87D7DC6A/constants.json` | 55 | analysis constants |
| `analyses/F1BF7491-BD10-4B54-99A6-40CE87D7DC6A/parameters.dt` | 32 | opaque blob |
| `analyses/F1BF7491-BD10-4B54-99A6-40CE87D7DC6A/result_sheets/B338A721-E949-4AEA-BA9F-BBFA9F676D37.json` | 394 | result view descriptor |
| `graphs/6888155C-6063-462E-B3F2-832527B8D983/sheet.json` | 290 | classic violin graph sheet |
| `graphs/6888155C-6063-462E-B3F2-832527B8D983/data.bin` | 21 231 | **`PCFFGRA4`** classic graph payload (opaque) |
| `info/1936C301-A23B-4110-8D90-A31AEBD3B3B7/sheet.json` | 834 | project info sheet |
| `misc/used_fonts.bin` | 130 | font table |

Directory members present: `analyses/`, `data/`, `data/sets/`, `data/sheets/`, `data/tables/`,
`graphs/`, `info/`, `misc/`, plus the six per-object directories.

**There is no `layouts/` directory in the seed.** Layouts are created on demand by the
`CreateLayout` script command; `archive.py:540` reads `layouts/<id>/data.bin` unconditionally and
would fail if the member were missing, so a layout object and its `data.bin` always appear together.

**Two tables, five datasets, one graph, one analysis, one info sheet, zero layouts** — that is the
complete seed object model, and it is exactly the "two-group Column + violin + descriptive" family
that the whole contract is built around.

### 3.3 `document.json`

Verbatim from the seed (abridged only in `uiSettings.navigator`):

```json
{
  "@class": "Document",
  "$id": "document.schema.json",
  "creationDate": "2026-09-07T00:00:00Z",
  "modificationDate": "2026-09-07T14:56:51Z",
  "createdBy":  {"name": "Prism", "user": "jdotc1", "version": "11.1.0.218", "platform": "Mac"},
  "modifiedBy": {"name": "Prism", "user": "jdotc1", "version": "11.1.0.218", "platform": "Mac"},
  "formatVersion": "1-6-1",
  "minFormatVersion": "1-2-0",
  "minPrismVersion": "10.1.0",
  "compatibility": [{"formatVersion": "1-0-0", "action": "warningOpen"}],
  "sheets": {
    "graphs":   ["6888155C-6063-462E-B3F2-832527B8D983"],
    "analyses": ["F1BF7491-BD10-4B54-99A6-40CE87D7DC6A"],
    "info":     ["1936C301-A23B-4110-8D90-A31AEBD3B3B7"],
    "data":     ["3514B9CE-3E16-45F5-9B53-8E34A78AC2D0"]
  },
  "uiSettings": {
    "currentSheetType": "Graph", "viewMode": "sheet", "galleryScaleFactor": 100,
    "nextDataSheetNumber": 1,
    "printer": { ...22 fields, defaults... },
    "navigator": {"width": 240, "sheetsPaneFraction": 50, "collapsedFolders": { ...8 flags... }},
    "currentSheets": {
      "data": "3514B9CE-...", "analysis": "F1BF7491-...",
      "graph": "6888155C-...", "info": "1936C301-..."
    }
  },
  "sheetAttributesMap": {
    "1936C301-...": {"title": "Project info 1"},
    "F1BF7491-...": {"title": "Descriptive statistics of observations"},
    "3514B9CE-...": {"title": "observations"},
    "6888155C-...": {"title": "observations"}
  }
}
```

Validation imposed by `archive.py:388-403`:

* `document["@class"] == "Document"` (exact) else `Archive document class is unsupported`.
* `formatVersion` must be a `str` **in** `SUPPORTED_FORMAT_VERSIONS` = `{"1-6-1"}`.
* `prism_version` is taken from `modifiedBy.version`, falling back to `createdBy.version`; if it is
  not in `VERIFIED_PRISM_VERSIONS` = `{"11.1.0.218"}` a **warning** is appended, not an error:
  ```python
  warnings.append(f"Prism writer version {prism_version} has not been empirically verified.")
  ```
  This is important — see §7.5: a Prism 11.2.0 build does **not** break inspection, it only warns.
* Sheet ID lists are read for the five kinds `("data", "graphs", "analyses", "layouts", "info")`,
  each entry a canonical UUID, no duplicates, and **no UUID may appear under two sheet kinds**
  (`Document assigns one sheet UUID to multiple sheet types`).
* The root ID lists are *lists*, and for `data` they must match the set of
  `data/sheets/<uuid>/sheet.json` members exactly (`archive.py:416`).
* `layers`/`media` are absent from `document.json`; layout content lives in the layout sheet.

### 3.4 Data sheets, tables, `content.json`, `data.csv`

`data/sheets/<sheetUuid>/sheet.json` (seed, source table):

```json
{
  "@class": "DataSheet",
  "$id": "sheets/data_sheet/data_sheet.schema.json",
  "uid": "3514B9CE-3E16-45F5-9B53-8E34A78AC2D0",
  "fenID": 0,
  "title": "observations",
  "table": {
    "@class": "DataTable",
    "$id": "sheets/data_sheet/data_table/data_table.schema.json",
    "uid": "DD3D56E6-7B90-4A57-828E-B1427B3E6151",
    "format": "column",
    "dataFormat": "y_single",
    "dataSets": ["9F686DC1-723D-48FC-9B71-65A083E20802",
                 "349BB870-7187-40AF-BB2D-AD67D88B1490"]
  },
  "font": {"family": "Arial", "size": 12.0},
  "flags": ["HIDE_ROW_TITLES"],
  "titleWidth": 60, "xSubColWidth": 141,
  "maxDataSets": 2048, "maxRow": 500000,
  "selectionRange": {"startCell": {"row": -3, "column": -2, "subcolumn": 0},
                     "endCell":   {"row": 499996, "column": 103, "subcolumn": 0}},
  "anchorRow": 0, "anchorColumn": 0, "firstSubColumn": 0,
  "rowTitlesWidth": 1, "subColumnTitleType": "default"
}
```

`data/tables/<tableUuid>/content.json`:

```json
{"$id": "sheets/data_sheet/data_table/data_table_storage.schema.json",
 "numberOfColumns": 2, "numberOfRows": 6, "version": 1}
```

`data/tables/<tableUuid>/data.csv` — **header-less**, comma-separated, one column per dataset:

```
1.23456789012345,2.5
2.2,3.75
3.1,4.5
4.8,6.25
5.9,7.5
6.6,9.25
```

That is the whole of the numeric payload. Note the 15-significant-digit first token
(`1.23456789012345`) — the archive preserves full precision, which is why
`prism_read_table` can report `raw_values` and why the export-table tool can copy bytes without
conversion.

Validation (`archive.py:176-210`, `438-458`):

* `content.json` `version` must be `int` and `== 1` (`Unsupported table storage version`).
* `numberOfRows`, `numberOfColumns` must be non-negative `int`.
* `rows > 500000 or columns > 10000 or rows*columns > 20_000_000` → `Table exceeds cell limit`.
* `data.csv` is read with `csv.reader(..., strict=True)`; `len(rows)` must equal `numberOfRows`
  and every row must have exactly `numberOfColumns` fields, else
  `CSV dimensions disagree with table metadata`.
* A NUL byte anywhere in the CSV → `NUL character in CSV`.
* Each token must match
  `^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$` (`_NUMBER`, `archive.py:33`);
  empty string ⇒ `None` (a genuine missing value); anything else ⇒
  `Unsupported observation token at dataset <id>, row <n>`; non-finite ⇒ `Nonfinite observation`.
* For the `column`/`y_single` branch, `rowTitlesDataSet` presence shifts the CSV column offset by 1
  (`offset = int(bool(table.get("rowTitlesDataSet")))`, `archive.py:445`) and the CSV column count
  must be `len(dataset_ids) + offset`, else `Unverified CSV-to-dataset mapping`.

### 3.5 `data/sets/<datasetUuid>.json`

Two shapes are accepted.

**Numeric observation dataset** (`_numeric_metadata`, `archive.py:213-228`) — the shape the
two-group Column seed uses:

```json
{"@class": "DataSet", "$id": "sheets/data_sheet/data_table/data_set.schema.json",
 "uid": "9F686DC1-723D-48FC-9B71-65A083E20802",
 "fenID": 0, "format": "y_single",
 "attributes": ["DS_ATTR_Y"],
 "replicates": [{"@class": "DriverReplicate", "valueType": "real",
                 "commonAttributes": ["NUMERIC"],
                 "decimalsLength": 3, "significantDigitsCount": 7,
                 "lastRow": 5, "firstRow": 0}]}
```

Required exactly: `attributes == ["DS_ATTR_Y"]`; exactly one replicate; `valueType == "real"`;
`commonAttributes == ["NUMERIC"]`; replicate keys a subset of
`{@class, valueType, commonAttributes, decimalsLength, significantDigitsCount, lastRow, firstRow}`.
**Any key containing `exclu`, `mask`, or `flags` (case-insensitive) aborts** —
`Fail closed on unverified flags rather than treating excluded cells as data.`

**Multiple-variable dataset** (`_mv_metadata`, `archive.py:231-262`, non-seed, read-only path):

* `@class == "VariableDataSet"`, `format == "y_single"`, `currentType ∈ {continuous, categorical, label}`.
* `attributes == ["DS_ATTR_Y"]` and `flags == []`.
* `commonAttributes ∈ {["NUMERIC"], ["NUMERIC","NOAUTODEC","USER"]}`.
* Replicate keys a subset of the wider set including `maxWidth`, `cellAttributes`.
* Each `cellAttributes` entry must be exactly `{"rows": "<digits>~<digits>"}`.
* A `valuesStorageData` member on the dataset is **not** parsed; it is surfaced as
  `value_origin: "calculated"` (when `@class == "TransformDataSource"`) or `"unverified_storage"`,
  with `values_parsed: false` and a warning.

The seed also contains three `format: "text"`, `DS_ATTR_RT` datasets that belong to the analysis
result table; they are reached only through `_mv_columns` and are not part of the observation path.

### 3.6 Analyses

`analyses/<analysisUuid>/sheet.json` (seed):

```json
{"@class": "AnalysisSheet",
 "$id": "analyses/sheet.schema.json",
 "uid": "F1BF7491-BD10-4B54-99A6-40CE87D7DC6A",
 "title": "Descriptive statistics of observations",
 "analysisClass": "DESCRIPTIVE_STATISTICS",
 "inputDataSets": [{"uid": "9F686DC1-..."}, {"uid": "349BB870-..."}],
 "inputSheets":   [{"uid": "3514B9CE-..."}],
 "resultSheets":  [{"uid": "B338A721-E949-4AEA-BA9F-BBFA9F676D37"}],
 "currentResultSheet": "B338A721-E949-4AEA-BA9F-BBFA9F676D37",
 "isCalculated": true }
```

`analyses/<uuid>/parameters.json` — verbatim from the seed, tab-indented:

```json
{
	"@class": "AnalysisParameters",
	"$id": "analyses/descriptive_statistics/parameters.schema.json",
	"version": "0.0.0",
	"analysisClass": "DESCRIPTIVE_STATISTICS",
	"content": {
		"data": {"handleReplicatesAs": "AVERAGE"},
		"calc": {"sum": false, "mean": true, "meanCI": false, "coefficientOfVariation": false,
		         "skewnessAndKurtosis": false, "minMaxRange": true, "median": true,
		         "medianCI": false, "percentiles": false, "geometricMean": false,
		         "geometricMeanCI": false, "harmonicMean": false, "harmonicMeanCI": false,
		         "quadraticMean": false, "quadraticMeanCI": false},
		"options": {"confidenceLevel": 95.0, "percentileLevel": 90.0},
		"output": {"significantDigitCount": 10,
		           "pValueStyle": {"type": "P_VALUE_STYLE_GP", "decimalDigitCount": 6}}
	}
}
```

`analyses/<uuid>/results.json` (2 634 bytes) holds
`content.status.error == "VALID"`, `content.samples` keyed arbitrarily, and per-sample
`id.col.uid` (the summary dataset) plus a `value` object of scalar results. The verifier reads it
as follows (`archive.py:511-532`):

```python
for sample in content["samples"].values():
    dataset_id = sample["id"]["col"]["uid"]
    values     = sample["value"]
    summaries.append({"dataset_id": dataset_id, **values})
```

with assertions that each summary dataset is in `inputDataSets`, is not duplicated, and does not
itself carry a reserved `dataset_id` key.

`analyses/<uuid>/result_sheets/<viewUuid>.json` — `{"uid": <viewUuid>, "dataSheet": <sheetUuid>, ...}`,
where `dataSheet` must resolve to one of the `data/sheets/*` objects **and must not be listed in
`document.sheets.data`** (`Analysis result view is incorrectly listed as a source table`).

`parameters.dt`, `constants.json`, `data.dt` are opaque to the Python layer (the `.dt` files are
32-byte blobs; `constants.json` is 55 bytes and is read only as an archive member presence check).

### 3.7 Graphs — two serialisations

| `sheet["@class"]` | `serialization` reported | Binary member | Interpretation |
| --- | --- | --- | --- |
| `FENGraphSheet` | header of `graphs/<id>/data.bin` | required | classic graph; **must be `PCFFGRA4`** |
| `GraphSheet` | `"MVGraph JSON"` | optional (`data.bin` may exist) | multiple-variable graph; parsed for bindings |

Seed graph sheet (FEN):

```json
{"@class": "FENGraphSheet", "$id": "sheets/graph_sheet.schema.json",
 "uid": "6888155C-6063-462E-B3F2-832527B8D983",
 "fenID": 0, "title": "observations", "isAutoCreated": true,
 "inputDataSets": ["9F686DC1-...", "349BB870-..."]}
```

For a FEN graph, `archive.py:478-482` reads `data.bin`, takes the first 8 bytes as an ASCII header,
and warns (does not fail) if the header is not `PCFFGRA4`:
`Graph <id>: unverified binary serialization header.` The upstream **backend** is stricter and
requires the header for its style adapters (`backend.py:751`):

```python
if graph.get('serialization') != 'PCFFGRA4':
    raise PrismError('UNSUPPORTED_NATIVE_GRAPH',
                     'The native style adapter accepts only the observed classic graph serialization.')
```

For an MV graph, `_mv_graph` (`archive.py:311-385`) walks `dataSheet`, `xVariables`, `yVariables`,
and every `colorVariable` / `labelsVariable` / `groupingVariable` inside `gdoSettings`,
`gdoSettingsExt`, `gdoSettingsExtended`, plus `axisX`/`axisY` → `segments`/`segments_ext` →
`labelsSource`. It returns `bindings[]`, `native_objects[]` (every `{"@class": ..., "uid": ...}` it
finds, with a JSON pointer), `data_sheet_ids`, `referenced_dataset_ids`, and explicitly
`"settings_merge_interpreted": False`.

Every graph also carries `inputDataSets`, which must all resolve to known dataset UUIDs.

### 3.8 Layouts

`layouts/<layoutUuid>/sheet.json` fields read by the inspector (`archive.py:534-541`):

| Field | Use |
| --- | --- |
| `linkedGraphSheets` | list of graph UUIDs, all must resolve; order preserved |
| `mediaCollection` | list; only `len()` is reported as `media_count` |
| `layouts/<id>/data.bin` | must exist; read but not decoded |

`@class` is inspected by two tools:
`FENLayoutSheet` is *required* for overlay composition (`backend.py:1039-1040`), and the
`mediaCollection` length plus link count gate axis alignment (`backend.py:995-996`):

```python
if len(selected['linked_graph_ids']) != 2 or len(set(selected['linked_graph_ids'])) != 2 \
        or selected['media_count'] != 0:
    raise PrismError('UNSUPPORTED_LAYOUT_ALIGNMENT',
                     'Alignment requires exactly two distinct native graph links and no layout media.')
```

`archive.py:540` reads `layouts/<id>/data.bin` unconditionally — a layout without that member is a
hard `Broken archive reference`.

### 3.9 `info/` and `misc/`

`info/<uuid>/sheet.json` is validated only for existence and canonical `uid`
(`archive.py:542-543`). `misc/used_fonts.bin` is not read at all. Neither participates in any
verification, so both are free to differ between platforms.

### 3.10 The exact script vocabulary the backend emits

All scripts are assembled as `list[str]` and passed to `Operation.script(commands, expected=...)`.
`runtime.quote()` (`runtime.py:45-49`) wraps every interpolated value:

```python
def quote(value: str | Path) -> str:
    s = str(value)
    if any(c in s for c in ('"', '\n', '\r', '\x00')):
        raise PrismError('INVALID_ARGUMENT', 'Prism script argument contains unsupported characters.')
    return '"' + s.replace('%', '%%') + '"'
```

Note: **`%` is doubled**, distinct from AppleScript quoting. The contract is pinned by
`test_runtime.py:38-46`:

```python
value = '/tmp/100% cohort/back\\slash %Y.prism'
assert runtime.quote(value)        == '"/tmp/100%% cohort/back\\slash %%Y.prism"'
assert runtime.apple_quote(value)  == '"/tmp/100% cohort/back\\\\slash %Y.prism"'
assert runtime.apple_quote('a"b')  == '"a\\"b"'
```

**Complete emitted command set:**

| Command (as emitted) | Emitted at | Windows RTF reference |
| --- | --- | --- |
| `Open "…"` | backend.py:217,383,416,446,467,497,510,527,536,562,591,607,689,847,886,890,903,948,1001,1063,1109,1132 | `Open [Prism filename]` ✔ |
| `Save "…"` | :383,398,416,425,446,447,467,476,527,536,537,562,564,591,593,607,689,825,847,886,890,903,948,1001,1063,1109,1132 | `Save <filename>` ✔ |
| `Close` | :217,398,425,447,476,510,527,564,593,607,689 | `Close` ✔ |
| `GoTo D, n` / `GoTo G, n` / `GoTo L, n` | :245,386,388,416,423,448,471,563,592,847,886,903,948,1001,1063,1109,1132 | `GoTo <section>, <sheet>, <view>` ✔ |
| `ClearTable` | :388,416,563 | `ClearTable <row>,<col>,<subcol>` ✔ (args optional) |
| `Import "…csv", 1, 1` | :388,417,563 | `Import <filename>, <row>, <col>` ✔ |
| `SetSheetTitle "…"` | :388,398,417,563,592,847… | `SetSheetTitle [new_name] <K>` ✔ |
| `DuplicateFamily "Additional ", clear` | :386,562 | `DuplicateFamily <prepend_text> <clear>` ✔ |
| `RecalcAll` | :276,394,536,593 | `RecalcAll` ✔ |
| `CreateLayout r, c, orientation, first, count` | :396,591 | `CreateLayout [#rows] [#columns] <#orientation> <#StartingGraphIndex <GraphsCount#>>` ✔ |
| `SetGraphTitle "…"` | :248 | `SetGraphTitle [Title]` ✔ |
| `SetAxisTitle X\|Y "…"` | :250 | `SetAxisTitle <X Y Y2> [Title]` ✔ |
| `SetAxisLimits Y bottom\|top\|interval <v>` | :253 | `SetAxisLimits [X Y Y2] <Segment #> [Bottom, Top, Interval #]` ✔ |
| `ApplyColorScheme "…"` | :255 | `ApplyColorScheme [scheme name]` ✔ |
| `ExportPDF "…"` / `ExportSVG "…"` / `ExportPNG "…"` | :475 | `ExportPDF [filename] <mode> <clear>` ✔ |
| `CreateLog` | runtime.py:203 | `CreateLog` ✔ |
| `OpenOutput "…", clear` | runtime.py:203,204 | `OpenOutput [filename], <clear>,<delimiter>` ✔ |
| `WVersion` | runtime.py:204 | `WVersion <;&>` ✔ |
| `WText "…"` | runtime.py:205 | `WText [text] , <;&>` ✔ |
| `CloseOutput` | runtime.py:204,205 | `CloseOutput` ✔ |

**Result: all 22 distinct commands used upstream exist on Windows.** No command is missing, and no
upstream script uses anything Windows-only.

Two Windows-only additions are available and useful:
* `Exit` — `Exit (Windows only)`, terminates the script. Could replace the implicit end-of-file
  behaviour and make the "script has finished" edge crisper.
* `SetScriptDialogTitle [dialog title]` and `CloseScriptDialog` — useful for deterministic
  window-title matching during UI automation (§7.6 R4).

Sample `.pzc` files shipped by GraphPad (`D:\Prism\SampleScripts\`) confirm real-world syntax and
show two divergences from the RTF card worth noting:

```
/* Repeatedly import data... */
SetPath ["Path name in quotes"]
OpenOutput Results.txt
Table Text
ForEach *.txt
  GoTo D 1
  ClearTable
  Import
  WTable "File Name", %F
  GoTo R 1
Next
```

Observations:
1. `GoTo D 1` — **space**, not comma, between section and index. Both forms work; upstream emits
   `GoTo D, 1`. Verified working upstream on macOS; **[UNVERIFIED]** whether the comma form is
   accepted by the Windows tokenizer. This is a one-character change if not.
2. `OpenOutput Results.txt` — **unquoted** filename in GraphPad's own sample. Upstream emits a
   quoted absolute path. See §7.6 R6.

### 3.11 Mutation flows, tool by tool

Each flow runs inside `_perform` → `_prepare` → `op.script(...)` → verify → `_publish`.

**`_prepare` (`backend.py:201-229`) — the checkpoint contract**

```python
ws = [w for w in windows() if w['path'] == str(path)]
if any(w['edited'] is not False for w in ws):
    raise PrismError('UNSAVED_CHANGES', ...)      # edited must be literally False
if creating:
    if path.exists(): raise PrismError('TARGET_EXISTS', ...)
    source, previous_hash = TEMPLATE, None
else:
    project(path)                                  # must be readable & valid
    source, previous_hash = path, digest(path)
    if expected_sha256 and expected_sha256 != previous_hash:
        raise PrismError('DOCUMENT_CHANGED', ...)
if ws: op.script([f'Open {quote(path)}', 'Close']) # normalise a clean-but-open doc
snapshot = op.directory / 'input.prism';  shutil.copy2(source, snapshot)
shutil.copy2(snapshot, op.directory / 'original.prism')   # never opened by Prism
if previous_hash and digest(snapshot) != previous_hash:
    raise PrismError('DOCUMENT_CHANGED', 'Source changed while its checkpoint was copied.')
```

Four durable artefacts are created per run: `input.prism` (opened), `original.prism` (never opened,
the tamper reference), `working.prism` (Prism's save target), and `operation.json`.

**`create_document` (`backend.py:374-405`)**

```
1  Open "input.prism"
2  Save "working.prism"
3  for i, table in enumerate(tables, 1):
4      if i > 1: GoTo D, 1 ; DuplicateFamily "Additional ", clear
5      write observations-{i}.csv  (+ provenance-{i}.json with input_sha256)
6      GoTo D, {i} ; ClearTable ; Import "observations-{i}.csv", 1, 1
7      SetSheetTitle "{table.name}"
8      fmt = _table_format(table)   # auto y_min/y_max/y_interval if unset
9      fmt.title ??= table.name ; fmt.y_title ??= "Time ({units})" ; fmt.x_title ??= ''
10     _format(i, fmt)              # GoTo G, i + title/axis/limits/scheme
11 RecalcAll
12 if layout: CreateLayout ceil(n/2), min(2,n), landscape, 1, n
13           GoTo L, 1 ; SetSheetTitle "Overview"
14 Save "working.prism" ; Close
expected = [working.prism]
assert len(tables)==len(tables) and len(graphs)==len(tables) and len(analyses)==len(tables)
```

Note line 4: the family duplication is seeded from **data sheet 1**, and `DuplicateFamily`
duplicates the whole family (data sheet + graph + analysis), which is why object counts stay 1:1:1.
Argument guard at `backend.py:376-379`: `.prism` suffix, `1 ≤ len(tables) ≤ 16`, unique names.

`_table_format` (`backend.py:258-272`) derives a "nice" axis from the data:

```python
lower, upper = min(values), max(values)
span = upper - lower or max(abs(upper), 1)
step = 10 ** math.floor(math.log10(span))
if span/step < 2: step /= 5
elif span/step < 5: step /= 2
if fmt.y_min is None: fmt.y_min = math.floor((lower - span*.25)/step)*step
if fmt.y_max is None: fmt.y_max = math.ceil((upper + span*.25)/step)*step
if fmt.y_interval is None: fmt.y_interval = step
if fmt.y_min >= fmt.y_max: raise PrismError('INVALID_AXIS_RANGE', ...)
```

Values are formatted as `{:.17g}` when written to `SetAxisLimits` (`backend.py:253`).

**`update_table` (`backend.py:407-436`)**

```
1  before = project(target) ; resolve table_id → selected['index']
2  write observations CSV (+ provenance)
3  Open "input.prism" ; GoTo D, {selected.index} ; ClearTable ; Import ; SetSheetTitle
4  for each graph whose input_dataset_ids == selected.dataset_ids:
        GoTo G, {graph.index} ; SetSheetTitle "{graph.title}"   # undo importer renames
        + _format(graph.index, _table_format(table))
5  _refresh(before) = RecalcAll + GoTo L, i for every layout
6  Save ; Close
```

Post-conditions: `_verify_table` on the target; every *other* table's `columns` unchanged
(`WRONG_TABLE_CHANGED`); `_verify_existing_graphs`; and `before['layouts'] == after['layouts']`
(`LAYOUT_LINK_MISMATCH`).

The comment at `backend.py:420-422` explains step 4 — a real, observed Prism behaviour the port must
replicate:

> *"Import can rename automatically named companion sheets from the temporary CSV basename.
> Retain every existing graph's navigator title independently of visible titles."*

**`_verify_table` (`backend.py:279-307`) — the precision contract**

```python
tolerance = expected.measurement_resolution * 1e-8 if expected.measurement_resolution else 0.0
...
errors = [0.0 if v == d else (abs(v-d) if v is not None and d is not None else math.inf) ...]
maximum = max(errors, default=math.inf)
if len(values) != len(desired) or maximum > tolerance:
    raise PrismError('PRECISION_OR_DATA_MISMATCH',
                     'Saved observations differ from input beyond the declared measurement precision.',
                     dataset_id=..., max_absolute_error=..., allowed_error=tolerance)
```

Trailing `None`s are stripped from both sides before comparison (leading/interior `None`s are
preserved and compared positionally), and `got['title'] != want.label` →
`GROUP_LABEL_MISMATCH`. Each column yields a `precision` record with
`exact_numeric_match`, `max_absolute_error`, `measurement_resolution`, `allowed_error`.

**`_verify_summaries` (`backend.py:310-333`) — native-statistics contract**

For every analysis with `analysis_class == "DESCRIPTIVE_STATISTICS"`:

* its summary dataset set must **equal** its `input_dataset_ids` (`MISSING_NATIVE_RESULTS`);
* `results.content.status.error == "VALID"` (`INVALID_NATIVE_RESULTS`);
* per dataset: `summary['n'] == len(values)` and
  `math.isclose(summary['mean'], statistics.mean(values), rel_tol=2e-14, abs_tol=2e-14)` and the
  same for `median` (`STALE_NATIVE_RESULTS`);
* the union of checked dataset IDs must equal **all** observation dataset IDs
  (`MISSING_NATIVE_RESULTS` — "Every observation dataset must have verified native descriptive coverage").

This is the core scientific integrity check: **Prism's saved results are recomputed in Python from
the saved observations and must agree.** It is entirely platform-independent.

**`_publish` (`backend.py:335-372`) — atomic publication**

```
1  checked = project(working)
2  summaries = _verify_summaries(checked)            # fail ⇒ no publish
3  refuse if target is open in Prism                 (DOCUMENT_OPEN)
4  creating:  refuse if target now exists            (TARGET_EXISTS)
   updating:  refuse if digest(target) != previous_hash (DOCUMENT_CHANGED)
5  refuse if cancel.request exists                   (CANCELLED)
6  temp = target.parent / f'.{target.name}.{run_id}.tmp' ; copy working → temp
7  creating:  os.link(temp, target)                  # atomic, no-overwrite
   updating:  re-verify hash, re-verify not open, os.replace(temp, target)
8  published = project(target, include_values=False)
9  write state/documents/{sha256(str(target))}.json registry record
10 if was_open: Open "target"
```

The complete-set check at step 3/7 is the anti-race design: the target must not be open before or
during the swap, and the swap itself is an `os.link` (create) or `os.replace` (update) on the
destination filesystem.

**Remaining flows** (all follow `_prepare` → script → verify → `_publish`):

| Tool | Commands | Post-conditions |
| --- | --- | --- |
| `format_graph` | `Open`, `_format`, `_refresh`, `Save`, `Close` | `before['tables'] == after['tables']` (`UNEXPECTED_DATA_CHANGE`) |
| `export` | `Open`, `_refresh`, per object `GoTo {G\|L}, i` + `ExportPDF/ExportSVG/ExportPNG "dest"`, `Save`, `Close` | output dir must not pre-exist (`OUTPUT_EXISTS`); magic-byte checks; `shutil.copytree(staging, output)` |
| `open_document` | `Open "target"` | exactly one window with `path == target` (`OPEN_NOT_VERIFIED`) |
| `close_document` | `Open`, `Close` | no window with that path afterwards (`CLOSE_NOT_VERIFIED`) |
| `save_document` | in place: `Open`, `RecalcAll`, `GoTo L…`, `Save`; Save-As: `Open`, `_refresh`, `Save "working"`, `Close`, publish, `Open "target"` | `_verify_summaries(after)`; Save-As refuses existing destination and preserves the source |
| `add_table` | `Open`, `GoTo D, 1`, `DuplicateFamily`, `GoTo D, n`, `ClearTable`, `Import`, `SetSheetTitle`, `_format`, `_refresh`, `Save`, `Close` | exactly one new table (`UNEXPECTED_OBJECT_COUNT`); name unique (`DUPLICATE_TABLE_NAME`); 1 graph + 1 analysis per table required (`UNSUPPORTED_STRUCTURE`) |
| `create_layout` | `Open`, `CreateLayout r, c, orientation, first, count`, `GoTo L, n+1`, `SetSheetTitle`, `RecalcAll`, `Save`, `Close` | graphs must be **consecutive document order** (`UNSUPPORTED_LAYOUT_ORDER`); `len(graphs) == rows*columns` (`INVALID_LAYOUT_GRID`); new layout's `linked_graph_ids == graph_ids` (`LAYOUT_LINK_MISMATCH`) |
| `recalculate` | `Open`, `_refresh`, `Save`, `Close` | observations unchanged (`UNEXPECTED_DATA_CHANGE`) |
| `export_table` | **no script** — copies `data/tables/<id>/data.csv` bytes out of the ZIP with `open('xb')` | source hash unchanged; destination must not exist (`OUTPUT_EXISTS`) |
| `configure_analysis` | offline repack → `Open "analysis-settings.prism"`, `_refresh`, `Save`, `Close` | see §3.16 |
| `format_native_graph` | `Open`, `Save`, `GoTo G, i` → **UI adapter** → `Open`/`_refresh`/`Save` → `close_saved_document` | `_verify_native_sources`, `_verify_existing_graphs`, layouts unchanged, `_verify_native_backup` |
| `create_graph` | `Open`, `Save`, `GoTo D, i` → **UI create** → `Open`,`Save` → `GoTo G, i`, `SetSheetTitle`, `_format` → optional **UI style** → save+close | exactly one new graph; bound to the source table; title preserved |
| `place_graph` | `Open`, `Save`, `GoTo L, i` → **UI place** | existing link set ∪ {graph_id}, nothing else changed |
| `align_layout` | `Open`, `Save`, `GoTo L, i` → **UI align** | exactly 2 distinct links, `media_count == 0`, all layouts unchanged |
| `compose_overlay_layout` | `Open`, `Save`, `GoTo L, i` → **UI compose** | layout rebuilt with exactly 4 requested links, `media_count == 0`; all *other* layouts byte-identical incl. `data.bin`; no new picture/media members |
| `resize_object` | `Open`, `Save`, `GoTo {G\|L}, i` → **UI resize** | observations unchanged |
| `annotate_layout` | `Open`, `Save`, `GoTo L, i` → **UI annotate** | token absent from `layouts/<id>/data.bin` in both UTF-16LE and UTF-8; final text present in at least one encoding |

**`_verify_overlay_archive` (`backend.py:794-818`)** is the most interesting verifier and is pure
ZIP byte comparison — fully platform-neutral:

```python
picture_suffixes = {'.png','.jpg','.jpeg','.gif','.tif','.tiff','.bmp','.webp',
                    '.heic','.svg','.pdf','.eps','.emf','.wmf','.pict','.pct'}
def picture_or_media(name):
    member = Path(name.lower())
    return member.suffix in picture_suffixes or any(
        part in {'media','images','pictures','embeddings'} for part in member.parts)
```
It asserts untouched layouts have identical member *sets* and identical bytes, and that no
picture/media member was added or replaced anywhere in the archive.

**`annotate_layout` token check (`backend.py:1150-1158`)** — the only place a text string is
searched inside an opaque binary:

```python
if token.encode('utf-16-le') in binary or token.encode('utf-8') in binary:
    raise PrismError('ANNOTATION_NOT_VERIFIED', 'Saved native layout still contains the temporary selection text.')
if annotation.text.encode('utf-16-le') not in binary and annotation.text.encode('utf-8') not in binary:
    raise PrismError('ANNOTATION_NOT_VERIFIED', 'Saved native layout does not contain the expected text.')
```

### 3.12 UUID semantics

* **Prism assigns every document-object UUID.** The Python layer never mints a document UUID.
  `_perform`/`_prepare` copy a template or the target, script Prism, and then **re-read** the
  result. New tables/graphs/analyses/layouts therefore have fresh UUIDs on every mutation, which
  is why the documented workflow mandates `prism_inspect` after creation
  (`README.md:138-144`).
* Lookups are exact, case-sensitive string compares on the already-validated canonical form:
  ```python
  # backend.py:45-49
  def lookup(doc, collection, identity):
      rows = [x for x in doc[collection] if x['id'] == identity]
      if len(rows) != 1:
          raise PrismError('OBJECT_NOT_FOUND', f'No unique {collection} object has the specified UUID.', id=identity)
      return rows[0]
  ```
  Scoped per collection — a graph UUID never matches a table UUID
  (`test_backend_safety.py::test_uuid_lookup_is_scoped_to_requested_object_type`).
* Where case-insensitivity is needed it is done explicitly: `configure_analysis` matches
  `analysis['id'].lower() == analysis_id.lower()` then uses the canonical `selected_id`
  (`analysis_settings.py:302-305`); `compose_overlay_layout` matches
  `graph['id'].lower() == identity.lower()` (`backend.py:1045`).
* Canonicality is enforced at ingest (`archive._uid`, `archive.py:54-63`):
  ```python
  parsed = uuid.UUID(value)
  if str(parsed) != value.lower(): raise ValueError(f"Noncanonical UUID at {location}")
  ```
  `NativeOverlayPanel.graph_uuid` applies the same rule at the model layer (`models.py:197-206`).
* UUIDs generated by the *runtime* (not the document):
  `run_id = uuid.uuid4().hex` (`runtime.py:172`); completion token
  `f'{run_id}:{number}:{uuid.uuid4().hex}'` (`runtime.py:201`); annotation selection token
  `'Prism label ' + uuid.uuid4().hex[:12]` (`native_style.py:399`); temp-file suffixes.
* **Preservation is asserted, not assumed.** Several verifiers compare the *identity order* of
  collections before vs after, e.g. `_verify_existing_graphs` (`backend.py:769-778`) requires
  `[g['id'] for g in saved] == [g['id'] for g in before]` and every key except `index` to be equal,
  raising `UNEXPECTED_GRAPH_CHANGE` / `GRAPH_LINK_MISMATCH`. Analysis parameter equality is compared
  as an exact JSON-semantic signature with `Decimal` floats (`backend.py:64-78`), specifically to
  avoid `2 == 2.0` and bool/number coercion hiding a change.

### 3.13 `sha256` revision semantics

Four distinct uses; conflating them is a porting error.

| Use | Computed how | Purpose |
| --- | --- | --- |
| `read_project(...)["sha256"]` | streaming `_hash_stream` over the file, bounded 1 MiB chunks (`archive.py:38-50`) | the **revision token** for optimistic concurrency |
| `expected_sha256` arg | compared to `digest(path)` before any dispatch (`backend.py:214-215`) | opt-in CAS; `DOCUMENT_CHANGED` on mismatch |
| `previous_hash` in `_publish` | re-verified twice, before staging and before `os.replace` | prevents clobbering a concurrently modified document |
| `input_fingerprint` | `sha256(json.dumps(inputs, sort_keys=True, allow_nan=False))` (`backend.py:171`) | idempotency key bound to the request payload |

Notes:
* `digest(path)` (`runtime.py:34-36`) reads the whole file into memory; `_hash_stream` does not.
  The former is used for operation-record hashing, the latter for the public revision token.
* `read_project` performs a **stat-identity stability check** (`archive.py:568-571`):
  ```python
  identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
  if identity(before) != identity(after):
      raise ValueError("Project changed while being inspected; retry after Prism saves")
  ```
* Run records persist `input_document_sha256`, `template_sha256`, `previous_target_sha256`
  (`backend.py:225-227`), plus per-step `script_sha256`, `output_baselines`, `output_sha256`.
* A publication registry record is written per target:
  `state/documents/{sha256(str(target))}.json` containing
  `{run_id, path, document_sha256, input_fingerprint, checkpoint}` (`backend.py:367-369`).

### 3.14 CSV export

`prism_export_table` (`backend.py:720-737`) performs **no numeric conversion at all**:

```python
with zipfile.ZipFile(target) as archive:
    payload = archive.read(f'data/tables/{table["table_id"]}/data.csv')
if digest(target) != before['sha256']:
    raise PrismError('DOCUMENT_CHANGED', 'Source changed during table export.')
output.parent.mkdir(parents=True, exist_ok=True)
with output.open('xb') as stream: stream.write(payload)
```

Contract: destination must be a **new file** (`OUTPUT_EXISTS`); bytes are copied verbatim, so saved
precision is preserved exactly; the returned `adapter` is the literal `'exact_saved_native_csv'`.
This is plain `zipfile` and `Path`, so it ports verbatim.

A second, different CSV path exists for *input*: `_data_csv` (`backend.py:231-241`) writes

```python
writer = csv.writer(stream, lineterminator='\n')
writer.writerow([c.label for c in table.columns])          # header row of group labels
for row in range(max(len(c.values) for c in table.columns)):
    writer.writerow(['' if row >= len(c.values) or c.values[row] is None
                     else repr(c.values[row]) for c in table.columns])
```

Two details that matter:
* `lineterminator='\n'` is **explicit** — on Windows, `csv.writer` would otherwise default to `\r\n`.
  Leave it alone; Prism's importer treats the first line as column titles, which is how group labels
  are assigned (verified by `_verify_table`'s `GROUP_LABEL_MISMATCH` check on dataset titles).
* Values are written with `repr()`, i.e. shortest round-trip float representation.
* A sidecar `provenance-{i}.json` records `{name, units, columns[{label, study_ids}], input_sha256}`.

### 3.15 Validation rules and hard limits (complete)

```python
# archive.py:23-31
SUPPORTED_FORMAT_VERSIONS = frozenset({"1-6-1"})
VERIFIED_PRISM_VERSIONS   = frozenset({"11.1.0.218"})    # warning-only
MAX_ARCHIVE_BYTES  = 512 * 1024 * 1024                    # 512 MiB
MAX_MEMBER_BYTES   = 128 * 1024 * 1024                    # 128 MiB
MAX_TOTAL_BYTES    = 512 * 1024 * 1024
MAX_MEMBER_COUNT   = 50_000
MAX_TABLE_CELLS    = 20_000_000
MAX_TABLE_ROWS     = 500_000
MAX_TABLE_COLUMNS  = 10_000
```

```python
# runtime.py:26-27
RECOVERY_EVIDENCE_LIMIT = 16 * 1024 * 1024
PLACEMENT_TRANSITION_SECONDS = 2.0
```

Archive-level rejections (`_Archive.__init__`, `archive.py:109-144`):
member-count cap; unsafe member path (empty, NUL, backslash, absolute, drive letter in first
segment, any segment in `{"", ".", ".."}`); duplicate member name; encrypted member
(`flag_bits & 1`); symlink member (`stat.S_ISLNK(external_attr >> 16)`); per-member size;
cumulative size; and **`archive.testzip()` CRC verification across every member including opaque
payloads** (`Archive CRC verification failed`).

JSON decoding is hardened (`archive.py:151-161`): `utf-8-sig` decode; `object_pairs_hook=_unique_object`
(duplicate key ⇒ `Duplicate JSON key`); `parse_float=_finite_json_float`; `parse_constant=_reject_constant`
(NaN/Infinity literals ⇒ `Nonfinite JSON constant`); and `UnicodeDecodeError`/`JSONDecodeError`/
`RecursionError` all become `Malformed JSON in <member>`.

Link integrity: `_ensure_links(identifiers, known, location)` raises
`Broken UUID link at <location>` for any dangling reference; `_ids` additionally rejects duplicate
UUIDs inside one list (`Duplicate UUID at <location>`).

Model-level limits: `create_document` `1..16` tables, unique names, `.prism` suffix
(`backend.py:376-379`); `resize_object` width `0.5–20` inches (`backend.py:1102-1103`);
`export` formats distinct subset of `{pdf,svg,png}` (`backend.py:457-458`);
`discover` caps at 100 `.prism` files (`backend.py:158`).

### 3.16 The one true archive writer: `analysis_settings.py`

This is the only module that mutates ZIP bytes, and it is worth understanding before porting.

**What it does.** Given a *closed* source checkpoint, a canonical analysis UUID, a partial
`DescriptiveSettings`, and `expected_source_sha256`, it:

1. Re-validates the whole archive and asserts the observed build exactly
   (`analysis_settings.py:294-311`):
   ```python
   if (document.get('@class') != 'Document' or document.get('$id') != 'document.schema.json'
           or observed['format_version'] != FORMAT_VERSION                 # '1-6-1'
           or observed['prism_version'] != PRISM_WRITER_VERSION            # '11.1.0.218'
           or not isinstance(writer, dict) or writer.get('name') != 'Prism'
           or writer.get('version') != PRISM_WRITER_VERSION
           or writer.get('platform') != 'Mac'):
       raise _schema_error('The source document version or schema is outside the observed Prism build.')
   ```
2. Validates the parameter document shape (`_validate_parameters`, `:123-152`), requiring
   `@class == "AnalysisParameters"`, `$id == "analyses/descriptive_statistics/parameters.schema.json"`,
   `version == "0.0.0"`, `analysisClass == "DESCRIPTIVE_STATISTICS"`, `data.handleReplicatesAs == "AVERAGE"`,
   direct booleans for `mean`/`median`/`minMaxRange`/`meanCI`/`sum`/`coefficientOfVariation` with
   `mean`, `median`, `minMaxRange` forced `true`.
3. Locates the **exact byte spans** of the five scalar tokens without reserialising anything
   (`_scalar_spans`, `:155-191`) and splices replacements in reverse order (`:211-212`).
4. Repacks the ZIP preserving **member order, member metadata and archive comment**:
   ```python
   output.comment = original.comment
   for info in original.infolist():
       payload = archive.read(info.filename)
       output.writestr(copy.copy(info), edited_parameters if info.filename == parameter_member else payload)
   ```
   with `_member_metadata(info)` (`:231-236`) capturing
   `filename, date_time, compress_type, comment, extra, create_system, create_version,
   extract_version, reserved, volume, internal_attr, external_attr`.
5. Re-opens the staged archive and asserts every member hash and every metadata tuple is unchanged
   except the one edited member (`:325-336`, `ARCHIVE_PRESERVATION_FAILED`).
6. Publishes with `os.link(stage, destination)` (`:339`) — atomic, no-overwrite — after re-verifying
   the source identity and hash, and retracts only its own untouched output if the final check fails
   (`:367-378`).

**What it does not do.** It never claims recalculation happened:

```python
'native_roundtrip_verified': False, 'native_recalculation_required': True,
'adapter_status': 'file_edit_requires_native_recalculation',
```

`backend.configure_analysis` then reopens the edited copy in Prism, recalculates, saves, and verifies
parameter round-trip, observation equality, object identity, and descriptive numbers
(`backend.py:659-718`).

**Port-critical:** the `writer.get('platform') != 'Mac'` gate at `analysis_settings.py:300` makes this
module **unusable on Windows as written**. Windows Prism writes `"platform": "Win"` (measured — §0.3).
Likewise `PRISM_WRITER_VERSION = "11.1.0.218"` will not match `"11.2.0.346"`. Both are one-line
changes but must be made deliberately, with the empirical evidence recorded, not silently loosened.
See §7.4.

### 3.17 Platform-independence verdict

| Module / concern | Verdict | Justification |
| --- | --- | --- |
| `errors.py` | **verbatim** | 10 lines, stdlib only |
| `models.py` | **verbatim** | pydantic only; no path or platform semantics |
| `archive.py` | **verbatim** | `zipfile`/`json`/`csv`/`hashlib`/`stat`/`uuid`; `1-6-1` and `PCFFGRA4` confirmed on Windows |
| `analysis_settings.py` | **2 constants + 1 predicate** | `PRISM_WRITER_VERSION`, `'Mac'` platform, and the `_member_metadata`/`os.link`/`os.replace` primitives (all available on NTFS) |
| `backend.py` §verification | **verbatim** | all verifiers operate on already-parsed dicts |
| `backend.py` §script composition | **verbatim** | command vocabulary confirmed present on Windows |
| `backend.py` §`_prepare`/`_publish` | **verbatim** | `os.link`, `os.replace`, `shutil.copy2` all available on NTFS |
| `backend.py` §`windows()` calls | **reimplement** | 15 call sites depend on macOS window enumeration |
| `runtime.py` §`Operation.script` dispatch | **reimplement** | `osascript` + Apple Event "open POSIX file" |
| `runtime.py` §lock/quarantine/recovery | **port** | `fcntl.flock` → `msvcrt.locking`; logic unchanged |
| `runtime.py` §`decode_log` | **verbatim** | handles UTF-8/16/32 incl. CRLF |
| `native_ui.py` | **reimplement** | 100 % AppleScript/JXA/Quartz/Vision/AppKit |
| `native_style.py` | **reimplement** | 100 % AppleScript/JXA/Quartz/AppKit pasteboard |
| `placement.py` | **drop or reimplement** | CoreGraphics display UUID + WindowServer geometry |
| `cli.py`, `server.py` | **verbatim** (proof: `cli.py` imports only `backend`, `errors`) |  |
| seed `templates/*.prism` | **regenerate on Windows** | Mac-authored; format-compatible but user/platform metadata and FEN payload provenance should be native |

---

## 4. Inspect / read layer

### 4.1 Entry points

```python
# backend.py:30-34
def project(path, *, include_values=True):
    try:
        return read_project(Path(path).expanduser().resolve(), include_values=include_values)
    except (ValueError, OSError) as exc:
        raise PrismError('INVALID_DOCUMENT', str(exc)) from exc

# backend.py:37-42
def path_arg(path):
    p = Path(path).expanduser()
    if not p.is_absolute():
        raise PrismError('INVALID_PATH', 'An absolute filesystem path is required.')
    quote(p)                      # validate the path is script-safe up front
    return p.resolve()
```

`path_arg` calls `quote()` purely for **early validation** — a path containing `"`, `\n`, `\r` or
NUL is rejected before any file work. On Windows this is where `%` and `"` in a directory name get
caught (§7.6 R6).

The tool wrappers are deliberately thin (`server.py:55-70`):

```python
def prism_inspect(path: str, include_values: bool = False):
    return invoke(project, path, include_values=include_values)
def prism_read_table(path: str, table_id: str):
    return invoke(lambda: lookup(project(path), 'tables', table_id))
def prism_read_analysis(path: str, analysis_id: str):
    return invoke(lambda: lookup(project(path), 'analyses', analysis_id))
```

`prism_read_table` / `prism_read_analysis` **re-read and fully re-validate the whole archive** on
every call — there is no cache. Cost is one ZIP parse plus CRC test per call; with the seed that is
trivial, with a 500 k-row table it is not, hence `MAX_*` guards.

### 4.2 `read_project` control flow

```
read_project(path, include_values)
├─ type(include_values) is not bool            → ValueError
├─ resolve(); stat(); must be S_ISREG          → 'Project must be a regular file'
├─ size > MAX_ARCHIVE_BYTES                    → 'Project archive exceeds size limit'
├─ open('rb'), hash stream, seek(0)
├─ ZipFile(stream)
│   └─ _Archive.__init__   … all §3.15 container checks incl. testzip() CRC
│       └─ _read_model(archive, include_values)
│            ├─ document.json → @class, formatVersion, prism_version, sheets
│            ├─ scan all members for data/sets/*.json and data/sheets/*/sheet.json
│            ├─ datasets / data_sheets / owners maps built & cross-checked
│            ├─ tables[]   ← ordered["data"]
│            ├─ graphs[]   ← ordered["graphs"]  (FEN header or MVGraph bindings)
│            ├─ analyses[] ← ordered["analyses"] (+ parameters, results, result_sheets)
│            ├─ layouts[]  ← ordered["layouts"]
│            └─ info[]     ← existence + uid only
├─ stat() again; identity tuple must be unchanged → 'Project changed while being inspected'
└─ return {'path', 'sha256', **model}
```

### 4.3 Supported object types and what each yields

| Collection | Supported `@class` / `format` | Keys returned |
| --- | --- | --- |
| `tables` | `DataSheet` whose `table.format == "column"` and `dataFormat == "y_single"` | `id, index, title, table_id, format, data_format, dataset_ids[], columns[], row_count, csv_column_count` |
| `tables` | `multivariable` / `y_single` | same, with `columns[] = {id, title, variable_type, native_metadata, value_origin, values_parsed, [values, raw_values]}` |
| `tables` | anything else | record with `columns: []` + warning `observation parsing unsupported for <format>/<dataFormat>` |
| `graphs` | `FENGraphSheet` | `id, index, title, input_dataset_ids[], serialization: 'PCFFGRA4', opaque_binary?` |
| `graphs` | `GraphSheet` | `id, index, title, input_dataset_ids[], serialization:'MVGraph JSON', native_parameters, native_objects[], bindings[], data_sheet_ids[], referenced_dataset_ids[], settings_merge_interpreted:false` |
| `analyses` | any `analysisClass` | `id, index, title, analysis_class, input_dataset_ids[], input_sheet_ids[], parameters, results, summaries[]` |
| `layouts` | any | `id, index, title, linked_graph_ids[], media_count` |
| `info` | any | validated for existence + canonical uid only; **not returned** |

Column dict shape for the two-group path (`archive.py:455-458`):

```python
column = {"id": dataset_id, "title": dataset.get("title", "")}
if include_values:
    column.update(values=values, raw_values=raw_values)
```

`include_values` is the **only** behavioural switch:
* `include_values=True` (default for `read_project`, but `prism_inspect` defaults to `False`)
  → `values` (parsed, `float | None`) **and** `raw_values` (the exact CSV token strings) are present.
* `include_values=False` → both keys **omitted**, but *all structural and numeric validation still
  runs* (`archive.py:550-553`). This is important: a metadata-only read is not a cheap read.

Why `raw_values` matters: `value_origin: "stored"` + `raw_values` lets a caller see the exact saved
token, which is how the precision contract is auditable independently of float64.

`prism_graph` `opaque_binary` (`archive.py:473-476`) is present only when the member exists:

```python
item["opaque_binary"] = {"member": member,
                         "header": binary[:8].decode("ascii", errors="replace"),
                         "size": len(binary),
                         "sha256": hashlib.sha256(binary).hexdigest()}
```

That `sha256` is the only stable handle on a classic graph's appearance. Preserve it.

### 4.4 Limits and boundaries of the read layer

* **Never extracts files.** Every read is `archive.read(member)` into memory; `_Archive.read`
  requires the name to be in the pre-validated `self.names` set. No temp dir, no path traversal.
* **No writing, no interpreting of geometry.** Classic `data.bin` is hashed and its 8-byte header
  reported; MVGraph JSON bindings are walked but the settings merge is explicitly
  `settings_merge_interpreted: False`.
* **MVGraph binding validation is partial by design** (`archive.py:484-485`):
  ```python
  warnings.append("MVGraph binding checks cover observed dataSheet, variable, axis labelsSource, "
                  "and settingsSource fields only; native object IDs, settings merges, and "
                  "rendering are not interpreted.")
  ```
* **Warnings, not errors**, on: unknown Prism writer version; unverified FEN binary header;
  unsupported table format; an analysis not marked `isCalculated`; a saved result `status.error`
  other than `"VALID"`; MVGraph presence.
* **Always-present warnings array** begins with the fixed string
  `"Graph/layout binary formatting is opaque; relationships_valid covers verified JSON links only."`
* Failure is always a `ValueError` from `archive.read_project` (wrapped into
  `PrismError('INVALID_DOCUMENT')` by `backend.project`) — never a partial result.

---

## 5. Native control layer (macOS)

Everything in this section is **macOS-only** and must be replaced. It is documented precisely so
the Windows replacement can preserve the *contract* while discarding the *mechanism*.

### 5.1 Module inventory by OS surface

| Module | OS dependency | Consequence for Windows |
| --- | --- | --- |
| `runtime.py` | `/usr/bin/osascript`, Apple Events, `System Events`, `fcntl`, `plistlib` reading `Contents/Info.plist` | dispatch + lock replaced; `decode_log`, `quote`, `write_json`, `digest` portable |
| `native_ui.py` | AppleScript, JXA, `Quartz` (CGEvent, CGWindowList, CGImage), `AppKit` (NSBitmapImageRep, NSPasteboard), `Vision` (OCR), `/usr/sbin/screencapture` | **wholesale replacement** |
| `native_style.py` | AppleScript/JXA + Quartz mouse/keyboard + AppKit pasteboard + NSText/RTF | **wholesale replacement** |
| `placement.py` | `ColorSync`/`CoreFoundation` via `ctypes.CDLL`, `Quartz.CGGetActiveDisplayList`, `AppKit.NSRunningApplication` | drop, or replace with `MonitorFromWindow`/`EnumDisplayMonitors` |

Concrete mac-only symbol counts: `Quartz` referenced ~45 times, `AppKit` 6 times, `Vision` 5 times,
`ctypes.CDLL` of absolute macOS framework paths twice (`placement.py:27-28`).

### 5.2 The dispatch mechanism (the one thing that must be re-created)

```python
# runtime.py:243-247
source = f'tell application {apple_quote(application_info()["path"])} to open POSIX file {apple_quote(script)}\n'
process = subprocess.Popen(['/usr/bin/osascript', '-'],
                           stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True)
process.stdin.write(source); process.stdin.close()
```

It sends the Apple Event **`open file`** to the Prism application with the `.pzc` path. Prism's
incoming-`.pzc` handler then executes it. The Apple Event sender is kept alive as a subprocess
purely so its exit code and lifetime can be used as *sender-cleanup evidence*.

`native_script_windows()` (`runtime.py:116-126`) documents the critical Windows-relevant behaviour:

```python
"""Identify modal dialogs and native script/controller progress windows.

Prism's incoming .pzc handler silently ignores scripts while a modal
session exists. A completion log is written before controller cleanup.
"""
return [window for window in windows()
        if window.get('modal') is True or window.get('title') == 'GraphPad Prism Script'
        or re.fullmatch(r'\d+% done', window.get('title') or '')]
```

Three title/state classes are treated as "Prism is busy":
1. any window whose `AXModal` attribute is `true`;
2. exactly the title `GraphPad Prism Script` (the script runner dialog);
3. any title matching `^\d+% done$` (the progress readout).

**All three exist on Windows** — `GraphPad Prism Script` is confirmed in `prism.exe` as UTF-16LE, and
`Prism Script Running` is its status text. So the *busy predicate* ports directly; only the window
enumeration call changes.

### 5.3 Adapter catalogue — what each tool requires

| Adapter | File:line | Mechanism | Requires |
| --- | --- | --- | --- |
| `menu(name, item, submenu)` | `native_ui.py:22-39` | System Events click on the leaf menu item; asserts `enabled`, then returns a nonce and requires the nonce back | Accessibility; foreground; menu item enabled |
| `_window_state()` | `:42-47` | JXA: `AXMain`, `AXDocument`, `name` of the AXMain window (else `windows[0]`) | Accessibility |
| `_active()` | `:50-51` | `frontmost of process "Prism"` | Accessibility |
| `foreground(path)` | `:54-86` | context manager: `placement.enforce()` → record previous frontmost bundle id → bring Prism front → find the one window whose `AXDocument == path.as_uri()` → `AXRaise` + `AXMain = true` → poll ≤5 s until `(path, main=True, active)` → yield pid → on exit restore previous frontmost | Accessibility **and** Screen Recording (because `enforce()` reads WindowServer geometry); `AXDocument` must be a `file:` URL |
| `close_saved_document(path)` | `:89-115` | verify exactly one window for path, `edited is False`, no modal → `foreground` → `File > Close` → poll ≤5 s for disappearance | Accessibility; foreground |
| `key(app, code, flags)` | `:118-127` | `Quartz.CGEventCreateKeyboardEvent` + `CGEventPost(kCGHIDEventTap)`; refuses if `not _active()` (`FOCUS_LOST`) | Accessibility **and** Input Monitoring |
| `_dialog_count` / `_dialog` | `:129-154` | AppleScript window-name count; waits ≤5 s for exactly 1; `enforce()` between counts | Accessibility |
| `close_dialog(title, button)` | `:157-174` | `AXPress` the named button; poll 60×50 ms for disappearance; `UI_DIALOG_NOT_CLOSED` | Accessibility |
| `classic_format_menu()` | `:177-202` | Scans `menu bar item "Change"` children for **`AXIdentifier == "Change.formatGraph"`**, requires exactly one, requires enabled, asserts the dialog was not already open | Accessibility |
| `classic_popup(description, value)` | `:205-228` | `first pop up button … whose description is <desc>` in `tab group 1 of window "Format Graph"`; AXPress; re-press if menu absent; select item; read back 20×50 ms | Accessibility |
| `classic_dataset(column, label)` | `:231-261` | Popup "Data set"; menu items whose **name ends with `":<A\|B>:<label>"`**; requires exactly one match | Accessibility |
| `native_color(target, color, opacity)` | `:269-332` | Open the `Colors` (NSColorPanel) window; require popup == `"RGB Sliders"`; set `Opacity` → AXConfirm; set a **1-bit-XOR transient colour** → AXConfirm; set final RGB → AXConfirm; close panel; read the originating well's `value` (`"rgb r g b a"` floats); quantise to 8-bit and require exact equality | Accessibility; Screen Recording for `enforce()` |
| `axes_frame(w, h, hide_axes, color)` | `:371-457` | `Change > Frame and Origin...` → dialog `Format Axes`; require **6 text fields**; set popup 10 = `"Custom"`; text field 3 = height, 4 = width; popup 7 = `Show/Hide both X and Y`; checkbox `Show Scale Bar` off when hiding; popup 9 = `"1/2 pt"`; read back 5 values; tolerance **0.005 in** because the dialog displays 2 decimals; then `_committed_scale_bar_hidden` reopens the dialog up to **twice** to prove the committed state | Accessibility |
| `_committed_scale_bar_hidden(expected)` | `:335-368` | Reopen the dialog; require `[expected_visibility, '0']`; if the scale bar came back on, toggle once in a **second native transaction** and re-verify | Accessibility |
| `_symbol_palette(app)` | `:460-479` | `CGWindowListCopyWindowInfo`; window owned by pid with `kCGWindowName == "Data Point Symbols"`; **exactly one**; bounds must equal `(233, 205)` | Screen Recording (window names) |
| `classic_bordered_circle()` | `:482-522` | Open the `Symbol shape` popup; re-read the palette geometry; click `(X+44, Y+16)` with CGEvent; require palette closure; require `Symbol border color` well enabled | Screen Recording + Accessibility |
| `owned_window(app, path)` | `:525-547` | `CGWindowList` rows with `kCGWindowOwnerPID == app`, `kCGWindowLayer == 0`, `kCGWindowName == path.name`; **exactly one**; bounds finite and > 0 | Screen Recording |
| `_blank_canvas(app, path, evidence, text)` | `:550-593` | `screencapture -x -o -l <windowNumber>`; require 32 bpp / 8 bpc; scan bottom-up for horizontal runs where **all channels ≥ 250** at three sample rows; required run width `min(430, max(180, len(text)*8))` px; margin 12 px, pad 24 px, 35 px bottom inset | Screen Recording + Accessibility |
| `contextual_paste(app, path, text, evidence)` | `:612-654` | Right-click the blank point; find the layer-101 menu window (exactly one); `screencapture` it; run `python -m prism_mcp.native_ui <png>` to OCR; require exactly one row whose text casefolds to `"paste"`; click it | Screen Recording + Vision |
| `_selection_canvas(path)` | `:657-660` | JXA: `splitterGroups[0].scrollAreas[0]` position/size | Accessibility |
| `_canvas_ocr_rows(rows, area, bounds)` | `:663-689` | Map the canvas rect into normalised window space; keep only OCR rows fully inside; validate every numeric | — (pure) |
| `select_text(app, path, text, evidence, add_to_selection)` | `:692-751` | `owned_window` → screenshot → OCR subprocess → normalise (`re.sub(r'[^\w]','')`, casefold, `0→o`) → substring match, else `difflib.SequenceMatcher ratio ≥ .96` when `len ≥ 15` → `--tiles` retry → require **exactly one** → re-verify window+canvas+active → click centre (`CGEventFlagMaskShift` if additive) | Screen Recording + Accessibility |
| `select_enclosed_graphs(...)` | `:754-859` | Requires `NSBitmapImageRep` with `samplesPerPixel==4, bitsPerPixel==32, bitsPerSample==8, hasAlpha, bitmapFormat==2, not planar, colorSpaceName=='NSCalibratedRGBColorSpace'`; flood-fill selection handles by colour rule `alpha>250 and blue>145 and green>red+10 and blue>green+20 and red>25`; require **exactly 4** components sized `7–10 px × 6–9 px` with fill ≥ .86; alignment tolerance 2 px; min span 40 px; reject overlap with any previously recorded frame (`UI_SELECTION_OVERLAP`); marquee in 8 drag steps; then require `Arrange > Group` to be enabled | Screen Recording + Accessibility + Input Monitoring |
| `annotate(...)` | `:862-867` | delegates to `native_style.annotate_text` | all of the above |
| `resize(path, kind, width, scale_text)` | `:870-890` | `Change > More Choices... > Resize Graph\|Resize Layout`; dialog `Resize Graph` / `Resize Layout(s)`; require `'in.'` among static texts; radio + text field 3 (graph) / 2 (layout); checkbox `Change point size of text proportionally` | Accessibility |
| `__main__` OCR worker | `:893-926` | `Vision.VNImageRequestHandler` + `VNRecognizeTextRequest` at `Accurate`; one region `(0,0,1,1)` or four `.6×.6` tiles at `x,y ∈ {0,.4}`; dedupe by identical text + >50 % bbox intersection; print JSON | Vision; runs as a **subprocess** to isolate the framework |

`native_style.py` adds six higher-level flows over the above:

| Flow | File:line | Composed of |
| --- | --- | --- |
| `format_classic(path, labels, style)` | `206-250` | `classic_format_menu` → per-column `classic_dataset` + `classic_popup`/`classic_color`/`classic_bordered_circle`/`_smoothing` → `_spacing` → `close_dialog('Format Graph')` → `_axes_text` → `axes_frame` |
| `_axes_text(style)` | `97-163` | `Change > Axes Titles...`; `Titles & Fonts` tab; `_axes_font` ×4; Y tick origin; additional-tick suppression via `Only regular ticks` radio or an empty tick table |
| `_axes_font(target, size)` | `59-94` | Clicks a fixed pixel offset in a **(821 × 665)** dialog — `_FONT_BUTTONS` offsets `title 114, y_title 276, x_labels 462, y_labels 492`, x offset 348 — then drives the font panel, requiring family `Arial` and face `Regular` |
| `_spacing()` | `166-189` | `Format Graph > Graph Settings`; sets text fields 1/3/4 to `35 / 58 / 58`; readback must be `'35, 58, 58'` |
| `_smoothing(value)` | `192-203` | Recursive AX search for a popup with `description == 'Smoothing'` |
| `place_graph(...)` | `253-302` | `Insert > Insert Prism Graph...` → `Place Graph on Layout`; verifies the target row's project text contains `(Current project)` **and the checkpoint filename**; selects row `graph_index+2`; requires the row's title field to equal `graph_title`; forces `Live link`; then `Size and Location` tab, 3 text fields, inches required, tolerance .00501 |
| `align_all_graphs(path, axes)` | `305-314` | focus canvas → Cmd key (clears selection) → `Arrange > Align X\|Y Axes` |
| `compose_overlay_layout(path, panels, evidence)` | `317-355` | Per panel: place violin at `y`, summary at `y + 0.2` (temporary offset so the error bar clears the title), marquee-select the pair **excluding prior panel frames**, `Align X Axes`, `Align Y Axes`, `Group`, then re-record the grouped frame with `frame_only=True` |
| `annotate_text(...)` | `386-477` | `_rtf` → clipboard save → paste `Prism label <12 hex>` token via `contextual_paste` → `select_text` → paste final RTF → `Edit > Paste` → `Arrange > Position Object...` → `Position Text` dialog, 5 fields, inches, width = native width + **0.08 in** margin → verify position within .00501 → clipboard restore |

`_rtf(text, size, color, bold, italic, alignment)` (`native_style.py:358-383`) is a **pure function**
with no OS dependency and is directly reusable on Windows:

```python
header = ('{\\rtf1\\ansi\\deff0{\\fonttbl{\\f0 Arial;}}'
          f'{{\\colortbl;\\red{red}\\green{green}\\blue{blue};}}'
          f'\\viewkind4\\uc1\\pard\\{paragraph}\\f0\\fs{int(size*2)}\\cf1\\b{int(bold)}\\i{int(italic)} ')
```

with UTF-16 code-unit escaping as signed `\uN?` escapes and `\ { }` escaped by backslash. The four
RTF contract tests (`test_native_style_contract.py:1-60`) are portable as-is.

### 5.4 Operation lock, quarantine, run-id, recovery

**Lock.** A single global advisory lock, deliberately **outside** the per-instance state directory
(`runtime.py:25`, `:402-425`):

```python
CONTROL_ROOT = Path.home() / 'Library/Application Support/PrismMCP-Control'

@contextlib.contextmanager
def locked(self, *, recovery=False):
    with (CONTROL_ROOT / 'prism.lock').open('a+') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise PrismError('PRISM_BUSY', 'Another native operation holds the Prism lock.')
        try:
            if not recovery and (CONTROL_ROOT / 'inflight.json').exists():
                ... raise PrismError('RECOVERY_REQUIRED', 'An earlier operation has uncertain completion.', checkpoint=...)
            app = application_info()
            if not app['installed']:          raise PrismError('APP_UNAVAILABLE', ...)
            if not app['version_compatible']: raise PrismError('UNVERIFIED_VERSION', ...)
            verify_running_application()
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
```

Three gates in one place: **mutual exclusion** (`PRISM_BUSY`), **quarantine** (`RECOVERY_REQUIRED`),
and **identity** (`APP_UNAVAILABLE`, `UNVERIFIED_VERSION`, `WRONG_APPLICATION`). The lock file is
opened `a+` and only ever `flock`ed — never written — so it is durable across crashes.
`test_runtime.py::test_global_lock_conflicts_across_different_state_directories` pins that two
`Runtime` instances with different `state_dir` still conflict, because `CONTROL_ROOT` is shared.

**Run identity.** `Operation.__init__` (`runtime.py:169-179`):

```python
self.run_id = uuid.uuid4().hex                      # 32 lowercase hex
self.directory = state / 'runs' / self.run_id       # mkdir(mode=0o700)
self.record = {'run_id': ..., 'kind': ..., 'status': 'created',
               'request_id': ..., 'created_at': time.time(),
               'input_fingerprint': sha256(json.dumps(inputs, sort_keys=True, allow_nan=False)),
               'target_document': inputs.get('path'), 'steps': [], 'directory': str(self.directory)}
```

Validation of a run id is strict and twofold: `status()` requires `len == 32` and all chars in
`0123456789abcdef` (`runtime.py:602-603`, `INVALID_RUN_ID`), and recovery additionally requires
`len(run_id) == 32` plus hex (`runtime.py:453-454`).

**Quarantine.** `CONTROL_ROOT/inflight.json` is written immediately **before** dispatch and deleted
only after every terminal condition is proven:

```python
# runtime.py:239-242
CONTROL_ROOT.mkdir(parents=True, exist_ok=True, mode=0o700)
inflight = CONTROL_ROOT / 'inflight.json'
write_json(inflight, {'run_id': ..., 'script': ..., 'log': ..., 'done': ...,
                      'token': ..., 'operation': str(self.directory / 'operation.json')})
```

While it exists, **every** mutation in **every** state directory is refused. That is the whole
quarantine mechanism: one tiny file plus a strict recovery gate.

**Completion evidence chain** (the heart of the contract). A step succeeds only if *all* of these
hold, in this order:

1. `step-<NN>/completed.txt` exists **and** its decoded content stripped equals the token;
2. the log's trailing text is exactly `COMPLETE! No Errors.`;
3. the Apple Event sender process exits **0** within 15 s;
4. no native script/progress/modal window remains within a further 10 s;
5. every `expected` output file exists and is non-empty (`MISSING_OUTPUT`);
6. every pre-existing expected output's `st_mtime_ns` **advanced** (`STALE_OUTPUT`);
7. `verify_running_application()` still passes;
8. only then: `status='succeeded'`, `output_sha256` recorded, `inflight.json` unlinked.

```python
# runtime.py:282-291
complete = done.is_file() and token == decode_log(done.read_bytes()).strip()
if complete and logtext.rstrip().endswith('COMPLETE! No Errors.'):
    native_terminal_verified = True
    if not step.get('native_completion_verified'):
        cleanup_uncertain = True
        step.update(native_completion_verified=True, native_terminal_outcome='completed',
                    native_cleanup_uncertain=True, ...)
```

The token also protects against **stale evidence**: a token is
`f'{run_id}:{number}:{uuid4().hex}'`, so a `completed.txt` from any previous run cannot match. Two
tests pin this: `test_success_rejects_token_substrings` and
`test_completion_evidence_from_before_dispatch_cannot_release_quarantine`.

The complementary failure path (`runtime.py:260-281`) treats
`PROBLEM! Not completed because of error.` as a *terminal* outcome: it dismisses only the exact
dialog for this exact script (`_dismiss_error`), waits for the sender and controller, and raises
`PRISM_SCRIPT_ERROR` including `native_error=logtext[-2500:]`.

**Timeout.** Never treated as success and never retried:

```python
# runtime.py:354-356
raise PrismError('PRISM_TIMEOUT', 'Native completion is uncertain; mutations are quarantined until recovery.',
                 run_id=self.run_id, log=str(log), timeout_seconds=timeout)
```

The comment above it is the design principle: *"Killing osascript never means Prism stopped. A
durable quarantine prevents races."*

**Recovery** (`Runtime.recover`, `runtime.py:430-599`) is a read-only-evidence-then-unlink procedure
with 23 distinct `RECOVERY_REQUIRED` rejections. It proves, in order:

| # | Proof |
| --- | --- |
| 1 | `inflight.json` exists (else `not_needed`), is a bounded regular file, is **not a symlink** |
| 2 | it parses as a JSON object with unique keys |
| 3 | `run_id` is 32 hex |
| 4 | `operation`, `script`, `log`, `done` are absolute, canonical (no `..`, no symlink, `resolve()==path`) |
| 5 | `operation.json` lives at `runs/<run_id>/operation.json` |
| 6 | `operation.run_id == run_id`, `operation.directory == operation_dir` |
| 7 | latest step index equals `len(steps)` |
| 8 | `script == step-<NN>/run.pzc`, `log == script.with_suffix('.log')`, `done == step-<NN>/completed.txt` |
| 9 | `token` starts with `f'{run_id}:{number}:'` and is followed by 32 hex; equals `step.completion_token` |
| 10 | script sha256 equals `step.script_sha256`; script contains `WText "<token>"` and `OpenOutput "<done>", clear` |
| 11 | `step.started_at_ns` is a positive int |
| 12 | `log.mtime_ns >= started_at_ns` (log is not from before the dispatch) |
| 13 | terminal text is either the error tail or (`completed.txt.mtime_ns >= started_at_ns` **and** content == token **and** log ends `COMPLETE! No Errors.`) |
| 14 | if Prism is running and any script window remains **or** `native_cleanup_uncertain`, refuse: *"Preserve open documents and close Prism before recovering this run."* |
| 15 | re-read **every** evidence file; all sha256 + mtime_ns must be unchanged |
| 16 | persist the recovery record **first**, then the operation record, then re-verify `inflight.json`'s own hash before finally unlinking it |

Recovery **never** marks the operation succeeded:

```python
'semantic_completion_verified': False,
error=PrismError('RECOVERED_UNVERIFIED_OPERATION',
                 'Native execution ended; the interrupted semantic operation was not verified.',
                 native_outcome=outcome).as_dict()
```

This is the single most portable part of the native layer: it is pure filesystem + JSON logic. The
only OS-dependent call inside it is `verify_running_application()` and `native_script_windows()`,
both isolated at the boundaries (`runtime.py:514`, `:536`).

**Durable state layout**

```
~/Library/Application Support/PrismMCP/                 (mode 0700)
├─ runs/<run_id>/
│   ├─ operation.json
│   ├─ input.prism            (opened by Prism)
│   ├─ original.prism         (NEVER opened — tamper reference)
│   ├─ working.prism          (Prism's save target)
│   ├─ observations-<n>.csv   + provenance-<n>.json
│   ├─ analysis-settings.prism  (only for configure_analysis)
│   ├─ analysis-settings-edit.json
│   ├─ before-save.prism        (only for save_document in place)
│   ├─ native-ui.json / native-create-graph.json / native-style-graph.json
│   ├─ native-checkpoint-close.json
│   ├─ exports/               (staging for export)
│   └─ step-<NN>/
│       ├─ run.pzc  run.log  completed.txt  engine-version.txt  run.log.txt
├─ requests/<sha256(kind:request_id)>.json      → {'run_id': ...}
├─ documents/<sha256(abs target)>.json          → publication registry
├─ recoveries/<recovery_id>.json
├─ last_verified.json
└─ cancel.request                               (touched to request cancellation)
~/Library/Application Support/PrismMCP-Control/         (mode 0700)
├─ prism.lock
├─ inflight.json
└─ window-placement.json
```

**The generated script** — exact skeleton (`runtime.py:203-205`):

```python
script.write_text('\n'.join(['CreateLog',
                             f'OpenOutput {quote(version_file)}, clear', 'WVersion', 'CloseOutput',
                             *commands,
                             f'OpenOutput {quote(done)}, clear',
                             f'WText {quote(token)}', 'CloseOutput', '']))
```

So every step's `.pzc` is: 4 fixed harness lines, the operation's commands, 3 fixed completion lines.
The `WVersion` line captures Prism's own version into `engine-version.txt`, recorded as
`step.native_version` — the per-step engine fingerprint.

### 5.5 Window / control lookup and export

* **Window enumeration** (`runtime.py:98-113`) is JXA over `System Events`, returning
  `{title, document_url, edited, modal}` per window, then deriving `path` by
  `unquote(urlparse(url).path)` and `resolve()`:

  ```python
  var doc = null; try {doc = w.attributes.byName('AXDocument').value()} catch(e) {}
  var edited = null; try {var bs = w.menuButtons().filter(b => b.description() === 'document actions');
    if (bs.length === 1) edited = bs[0].name() === 'Edited';} catch(e) {}
  return {title: w.name(), document_url: doc, edited: edited, modal: w.attributes.byName('AXModal').value()};
  ```

  **`edited` is tri-state and load-bearing.** `_prepare` requires `edited is not False` to refuse
  (`backend.py:203`), i.e. `False` means provably clean, and `None` (unreadable) counts as dirty.
  On Windows the equivalent must be equally tri-state — a boolean default of `False` would silently
  destroy the guarantee.

* **Control lookup** is by AX `description` / `name` / `AXIdentifier`, never by pixel coordinates,
  except in three explicitly-validated places: `_FONT_BUTTONS` offsets in the 821×665
  `Format Axes` dialog (`native_style.py:51-70`), the symbol palette click
  `(X+44, Y+16)` after asserting bounds `(233, 205)` (`native_ui.py:501`), and OCR-derived clicks
  after a uniqueness proof.

* **Export** is *not* a UI operation at all — it is script commands
  (`ExportPDF`/`ExportSVG`/`ExportPNG`), so it is the most portable part of the native layer:
  ```python
  for collection, section, prefix in [('graphs','G','graph'), ('layouts','L','layout')]:
      for obj in before[collection]:
          commands.append(f'GoTo {section}, {obj["index"]}')
          for fmt in formats:
              dest = staging / f'{prefix}-{obj["index"]}.{fmt}'
              files.append(dest)
              commands.append(f'Export{fmt.upper()} {quote(dest)}')
  ```
  followed by magic-byte validation (`%PDF-`, `<svg` in the first 5000 bytes, the 8-byte PNG signature)
  and `shutil.copytree(staging, output)`. This whole block ports verbatim.

* **`resize_object` and `annotate_layout` are the only two tools that require a *foreground**
  Prism window and real UI interaction for their core effect; everything else that needs UI is a
  *styling* nicety over a document already mutated by script.

### 5.6 What "completion" means, precisely

The design distinguishes four states, and tools report which one they reached:

| State | Meaning | Reported as |
| --- | --- | --- |
| dispatched | the Apple Event was accepted | *(never reported as anything)* |
| terminal | Prism wrote `COMPLETE! No Errors.` **and** the nonce matched | `step.native_completion_verified = True` |
| cleaned up | sender exited 0 and no script window remains | `step.native_control_ready = True` |
| semantic | outputs exist, are fresh, and the archive re-verifies | tool returns `ok: true` |

`docs/OPERATIONS.md:21-23` states it in one sentence: *"Completion requires the matching native
token/log, sender success, and controller cleanup. A progress panel disappearing is insufficient."*

---

## 6. Configuration, environment, paths, tests, dependencies

### 6.1 Environment variables (complete — there are exactly two)

| Variable | Read at | Default | Effect |
| --- | --- | --- | --- |
| `PRISM_MCP_APP` | `runtime.py:76` | `/Applications/Prism 11.app` (`runtime.py:22`) | Application path used for `application_info()`, `verify_running_application()`, and the Apple-Events target |
| `PRISM_MCP_STATE_DIR` | `runtime.py:397-398` | `~/Library/Application Support/PrismMCP` | Per-instance durable state root |

`Backend.__init__(state_dir=None)` also accepts an explicit state dir (`backend.py:82-83`), used by
the tests. **`CONTROL_ROOT` is deliberately not configurable** — that is what makes the lock global.

### 6.2 Constants that encode the pinned target

```python
# runtime.py:22-27
APP              = Path('/Applications/Prism 11.app')
BUNDLE           = 'com.GraphPad.Prism'
VERIFIED_VERSION = ('11.1.0', '110218')
CONTROL_ROOT     = Path.home() / 'Library/Application Support/PrismMCP-Control'
RECOVERY_EVIDENCE_LIMIT = 16 * 1024 * 1024
PLACEMENT_TRANSITION_SECONDS = 2.0

# archive.py:23-24
SUPPORTED_FORMAT_VERSIONS = frozenset({"1-6-1"})
VERIFIED_PRISM_VERSIONS   = frozenset({"11.1.0.218"})

# analysis_settings.py:38-46
ADAPTER_STATUS         = 'file_edit_requires_native_recalculation'
FORMAT_VERSION         = '1-6-1'
PRISM_WRITER_VERSION   = '11.1.0.218'
PARAMETERS_SCHEMA      = 'analyses/descriptive_statistics/parameters.schema.json'
PARAMETERS_VERSION     = '0.0.0'
ANALYSIS_CLASS         = 'DESCRIPTIVE_STATISTICS'
CONFIDENCE_CANDIDATES  = (90.0, 95.0)
SIGNIFICANT_DIGIT_CANDIDATES = (6, 10)
```

`application_info()` (`runtime.py:75-83`) reads `Contents/Info.plist` and returns:

```python
{'installed': plist.is_file(), 'path': str(path), 'bundle_id': CFBundleIdentifier,
 'version': CFBundleShortVersionString, 'build': CFBundleVersion,
 'version_compatible': (version, build) == VERIFIED_VERSION}
```

Note the shape: **`installed` and `version_compatible` are separate booleans** and both are consumed
independently by `locked()`.

### 6.3 Test strategy

18 modules, 5 153 lines, ~250 test functions, `testpaths = ["tests"]`, `pytest==9.0.3`.
**No test launches Prism.** The strategy is layered:

1. **Pure-function tests** — `quote`, `decode_log`, `_rtf`, `_canvas_ocr_rows`, `_table_format`,
   `_verify_table`, `_verify_summaries`, `_analysis_parameter_signature`, `_scalar_spans`.
2. **Archive tests over the real bundled seed** (`test_archive.py`) plus programmatically damaged
   copies written to `tmp_path`: unsafe ZIP paths, duplicate members, oversized members, bad CRC,
   duplicate JSON keys, non-finite JSON, dangling links, result-sheet-as-source, format-version
   mismatch, snapshot-changed-during-read.
3. **Native dispatch mocked at `Operation.script`** — the runtime tests drive the poll loop by
   writing `run.log`, `completed.txt` and output files from the test, then asserting the state
   machine: `test_success_requires_current_token_and_native_completion_tail`,
   `test_success_rejects_token_substrings`, `test_missing_output_cannot_be_reported_as_completed`,
   `test_native_timeout_terminates_only_helper_and_keeps_quarantine`,
   `test_terminal_output_waits_for_sender_and_controller_cleanup_before_success`.
4. **UI adapter tests with the AppleScript/JXA layer stubbed** — the `osa` monkeypatch returns
   canned strings and asserts both the dispatch and the *readback* logic, including failure paths:
   `test_owned_palette_selection_requires_closure_and_border_readback`,
   `test_scale_bar_reenabled_during_commit_is_repaired_then_verified_in_a_new_dialog`.
5. **Negative/failure acceptance** (`test_mcp_failure_acceptance.py`) — 17 malformed MCP cases, each
   checked against the *real* official SDK's validation behaviour so that a backend error can never
   be mislabelled as an SDK validation error.
6. **Differential acceptance** (`test_mcp_analysis_differential.py`) — an independent
   scipy-free t-based CI computation compared against Prism's saved result text, plus a CSV reader
   that retains quoted tokens and scientific notation.

Dependency on `scipy` is **dev-only** (`test_configure_analysis.py:109`,
`experiments/mcp_analysis_differential.py:31`); `fitz`/`pymupdf` appears nowhere in the public tree
(its consumers were the stripped private acceptance runners, `VERIFICATION.md:29-35`).

### 6.4 Dependency inventory and rationale

| Dependency | Version | Where used | Why it exists | Windows |
| --- | --- | --- | --- | --- |
| `mcp` | `==2.1.1` | `server.py` | the MCP SDK itself: `MCPServer`, `types.CallToolResult`, `types.TextContent`, `types.ToolAnnotations` | **keep** |
| `pydantic` | `==2.12.5` | `models.py`, `analysis_settings.py`, `backend.py` | strict, `extra="forbid"` input validation with structured errors; `ConfigDict(strict=True, frozen=True)` is what makes bool/number ambiguity impossible | **keep** |
| `openpyxl` | `==3.1.5` | *nothing* | **declared but never imported** in `src/`, `tests/` or `experiments/`. Vestigial — almost certainly a leftover from a stripped private importer. Dropping it removes a dependency with zero code change. | **drop or keep** |
| `pyobjc-framework-quartz` | `==12.2.2` | `native_ui.py`, `native_style.py`, `placement.py` | CGEvent synthesis, CGWindowList enumeration, CGImage pixel access | **remove** |
| `pyobjc-framework-vision` | `==12.2.2` | `native_ui.py:__main__` | local OCR for locating a just-inserted text label | **replace** (see §7.6 R5) |
| `hatchling` | `==1.29.0` | build backend | wheel packaging of `src/prism_mcp` | keep |
| `pytest` | `==9.0.3` (dev) | tests | — | keep |
| `scipy` | `==1.17.1` (dev) | differential CI check | independent t-distribution reference | keep (dev) |
| `pymupdf` | `==1.26.7` (dev) | no import found in public tree | private visual-review tooling | optional |

`pyproject.toml:7` pins `requires-python = ">=3.12,<3.14"`. This machine has Python 3.12.1 and
`uv` available, so the upstream dev/test loop is reproducible here for the *portable* modules.

---

## 7. Windows port plan

### 7.1 Environment facts measured on this machine

| Fact | Value | How measured |
| --- | --- | --- |
| Executable | `D:\Prism\prism.exe`, 108 808 984 bytes | `Get-ChildItem` |
| `FileVersion` / `ProductVersion` | `11.2.0` / `11.2.0` | `(Get-Item).VersionInfo` |
| `FileDescription` | `GraphPad Prism 11.2.0` | idem |
| `CompanyName` | `GraphPad Software, LLC.` | idem |
| Running build | **`346`** (window title `GraphPad Prism 11.2.0 (346)`) | `Get-Process prism` |
| Companion modules | `Core.dll` 318 KB, `BridgeCLR.dll` 5.7 MB, `UILib.dll` 328 KB, `FreeImage.dll`, `Microsoft.Web.WebView2.Core.dll`, `Microsoft.Web.WebView2.Wpf.dll`, `WebView2Loader.dll`, `PrismSearchPlugin64.dll` | directory listing |
| Architecture | x64, .NET + WebView2 hybrid (an `EBWebView` browser profile is created in `%APPDATA%`) | path inspection |
| Script reference card | `D:\Prism\ScriptHelper.rtf` (112 lines of commands) | direct read |
| Sample scripts | `D:\Prism\SampleScripts\Monte Carlo simulations.pzc`, `Repeatedly Import Data.pzc` | direct read |
| Old XML schema | `D:\Prism\PrismXMLSchema.xml` (13 KB, "XML Schema for storing data and info tables from GraphPad Prism 9.0") — this is the **`.xml`/`.pzfx` export schema, not the `.prism` format**. Not needed. | direct read |
| Per-user state | `%APPDATA%\GraphPad Software\Prism\` contains `prism-license.lic`, `cloud.key`, `11.0\host.ini`, `11.0\Prism 11 log.txt`, `EBWebView\` | directory listing |
| No `ColorSchemeIdentifiers.plist` anywhere under `D:\Prism` | confirmed by recursive search | — |
| Toolchain | `python.exe` 3.12.x, `py.exe`, `uv.exe` present; **`git` absent** | `Get-Command` |

**Registry / COM surface** (measured):

| Key | Value |
| --- | --- |
| `.prism` → `Prism.DocumentBundle` | `OpenWithProgids` only |
| `Prism.DocumentBundle\shell\open\command` | `"D:\Prism\prism.exe" "%1"` |
| `Prism.DocumentBundle\shell\print\command` | `"D:\Prism\prism.exe" /p "%1"` |
| **`.pzc` → `Prism.Script`** | **`shell\open\command` = `"D:\Prism\prism.exe" "%1"`** |
| `Prism.Script\DefaultIcon` | `"D:\Prism\prism.exe",15` |
| `Prism11.Document\CLSID` | `{10FF84F8-C7E4-43B3-8613-E9CB9C5C442B}` → `LocalServer = "D:\Prism\prism.exe"`, `InProcHandler = OLE2.DLL`, `Insertable`, verbs `&Edit`/`&Print` — **OLE embedding server, not automation** |
| **`Prism.Command\CLSID`** | **`{10FF84FB-C7E4-43B3-8613-E9CB9C5C442B}` → `LocalServer = "D:\Prism\prism.exe" /Automation`, `InProcHandler = OLE32.DLL`** |
| `Prism.Command` `TypeLib` / `Programmable` subkeys | **absent** → late-bound `IDispatch` only, no registered type library |
| Other ProgIDs present | `Prism.Document`, `Prism.Script`, `Prism.Template`, `Prism4..Prism11.Document`, `Prism5..Prism11.XMLDocument`, `Prism10.Template` |

`prism.exe` also contains a UTF-16LE **self-registration string block** listing `LocalServer`,
`/Automation`, `InProcHandler`, `OLE32.DLL`, `ProgID`, `quit`, `visible` and all the ProgIDs — i.e.
Prism writes these keys itself and the automation object is Application-like (`.Visible`, `.Quit`).

**Live dispatch evidence already on disk** (produced before this analysis, not by it):

```
D:\skill大全\MCP\prism-windows-mcp\.analysis\probe\probe.pzc   (97 bytes)
    SetPath "D:\skill??\MCP\prism-windows-mcp\.analysis\probe"
    OpenOutput "probe.txt"
    CloseOutput
D:\skill大全\MCP\prism-windows-mcp\.analysis\probe\probe.log   (69 bytes)
    09 "Open output file Failed!" 0D 0A
    "PROBLEM! Not completed because of error." 0D 0A
```

Two hard conclusions:
1. **Handing a `.pzc` file to Prism executes it** — the log was created and the terminal error line
   was written to it, in Prism's own `.log`-next-to-script convention (`<script>.log`), **without any
   `CreateLog` command in the script**.
2. **Something in that script failed** — most plausibly the CJK path (`skill大全` was replaced by
   `skill??`) and/or the quoted `OpenOutput` filename. Both are treated as top risks (R3, R6).

Note also that each launch created a **new** `prism` process (two were observed at 16:09:37 and
16:09:48 alongside the pre-existing 15:36:02 instance, both titled `Calculating`), so on Windows the
single-instance assumption does not hold by default.

### 7.2 Automation substrate: decision matrix

| Substrate | Mechanism | Coverage | Pros | Cons | Verdict |
| --- | --- | --- | --- | --- | --- |
| **`.pzc` script file via ShellExecute** | write `step-NN\run.pzc`, then `ShellExecuteW(None,"open",script,...)`; Prism's `.pzc` handler runs it | **every** command in §3.10 — create/import/recalc/layout/format/export/save/open/close | identical command language; identical terminal log strings; identical nonce mechanism; already proven to dispatch here; **zero per-tool porting** | no sender exit code; runs at Prism's own dialog cadence; blocked while a modal is open | **PRIMARY** |
| **UI Automation (`pywinauto` uia backend / raw `IUIAutomation` via `comtypes`)** | tree walk, `Invoke`/`SetValue`/`ExpandCollapse` patterns | window enumeration, menu items, dialog controls, list rows | native, no extra software; gives the `edited`/modal signals the contract needs | Prism 11.2's canvas is WebView2-backed; dialog control IDs and AX `description` names have no direct Windows analogue; fragile across builds | **SECONDARY — required for 7 tools, and for `windows()`** |
| **COM `Prism.Command`** (`prism.exe /Automation`, `OLE32` handler) | `CoCreateInstance` → `IDispatch`, `GetIDsOfNames` probing | unknown — an Application-like object with `.Visible`/`.Quit`; possibly an `Execute`/`Run`/`Command` method that would bypass the file round-trip | would remove the `.pzc` file hop and give a real synchronous call | **no registered TypeLib** → no introspection; method names unknown; may be a legacy OLE-app artefact; **not verifiable without launching a licensed Prism** | **EXPERIMENT ONLY** (one 30-line probe, gated behind a feature flag) |
| **Command-line switches** | `prism.exe <file>` opens; `/p` prints; `/Automation` starts the COM server | open/print only | trivial | no script or mutation verbs exposed | insufficient alone |
| **`.prismt` template + direct archive edit** | repack JSON like `analysis_settings` does | any JSON member | no UI at all | classic graph/layout binaries are opaque; cannot create drawings, layouts, or native results | **rejected** as a primary path; keep only for `configure_analysis` |

**Recommended architecture:** `.pzc` for all science, UIA for `windows()` plus the seven UI-adjacent
tools, COM as a documented dead end with a probe.

### 7.3 Module-by-module mapping

| # | Upstream file | Windows file | Action | Effort |
| --- | --- | --- | --- | --- |
| 1 | `errors.py` | `errors.py` | **copy verbatim** | 0 |
| 2 | `models.py` | `models.py` | **copy verbatim** | 0 |
| 3 | `archive.py` | `archive.py` | **copy verbatim** — `1-6-1`, `PCFFGRA4`, limits, CRC, JSON hardening all confirmed cross-platform | 0 |
| 4 | `analysis_settings.py` | `analysis_settings.py` | copy; change `PRISM_WRITER_VERSION`; change the `platform` predicate to accept `"Win"`; keep everything else (the `os.link` no-overwrite publish and metadata-preserving repack work on NTFS) | 1 h |
| 5 | `backend.py` | `backend.py` | copy; re-point `from .runtime import ... windows ...` to the new window source; keep all 1 163 lines of script composition, verification and publication; keep `_native_graph_adapter` lazy import as the capability gate | 1–2 d |
| 6 | `runtime.py` | `runtime.py` + `dispatch.py` | keep `Operation`, `Runtime`, `recover`, `status`, `decode_log`, `quote`, `write_json`, `digest`; replace `osa`/dispatch/`verify_running_application`/`windows`/`native_script_windows`; replace `fcntl` | 2–3 d |
| 7 | `native_ui.py` | `win_ui.py` | reimplement: window enumeration, dialog wait/press, menu/control lookup, colour, dialog field I/O, screenshot, OCR, selection rectangles | 5–10 d |
| 8 | `native_style.py` | `win_style.py` | reimplement the seven flows; **keep `_rtf` verbatim** and all of `_FONT_BUTTONS` only if the Windows dialog really is 821×665 (it will not be — re-derive) | 5–10 d |
| 9 | `placement.py` | `win_placement.py` | replace display identity with `EnumDisplayMonitors`/`DISPLAY_DEVICE\DeviceID` and window geometry with `GetWindowRect`; or drop and no-op `enforce()` | 0.5–1 d |
| 10 | `server.py` | `server.py` | copy; update the `instructions` string (it names Prism 11.1) and tool docstrings that assert macOS evidence | 0.5 h |
| 11 | `cli.py` | `cli.py` | **copy verbatim** | 0 |
| 12 | `templates/column_violin_summary.prism` | `templates/column_violin_summary_win.prism` | **regenerate natively on Windows** (§7.5) | 0.5 d |
| 13 | `docs/*.md`, `README.md`, `pyproject.toml`, `bin/prism-mcp` | new equivalents | rewrite for Windows; drop `pyobjc`, drop `openpyxl`; add UIA dependency | 0.5 d |
| 14 | `tests/` | `tests/` | see §7.7 | 2–3 d |

**Files that copy verbatim, with no edits at all:** `errors.py`, `models.py`, `archive.py`, `cli.py`,
and the pure helpers inside `runtime.py` (`quote`, `decode_log`, `write_json`, `digest`).

**Lines that must change in `backend.py`:** only the import at `backend.py:25` and the 15 call sites
that consume `windows()` — everything else is platform-free. Those call sites are:

| Line | Use |
| --- | --- |
| 88 | `capabilities()` — control probe |
| 165 | `discover()` — reported window list |
| 184 | `_perform()` — modal pre-flight (`PRISM_MODAL`) |
| 202-203 | `_prepare()` — dirty/open check |
| 217 | `_prepare()` — normalise a clean-but-open doc |
| 338 | `_publish()` — target must not be open |
| 362 | `_publish()` — target must not have been reopened mid-swap |
| 498-499 | `open_document()` — exactly one matching window |
| 507-511 | `close_document()` — dirty check + post-close check |
| 533 | `save_document()` — window list in the result |
| 542 | `save_document()` — idem |
| 681 | `configure_analysis()` — checkpoints must not be open |
| 687 | `configure_analysis()` — re-check before dispatch |

That is the complete Windows/window coupling in 1 163 lines — a clean seam.

### 7.4 Required constant and gate changes

These are the *only* places where a value encodes "macOS Prism 11.1.0".

| Location | Current | Required on Windows | Notes |
| --- | --- | --- | --- |
| `runtime.py:22` `APP` | `Path('/Applications/Prism 11.app')` | `Path(r'D:\Prism\prism.exe')` (or `%ProgramFiles%`) | also settable via `PRISM_MCP_APP` |
| `runtime.py:23` `BUNDLE` | `'com.GraphPad.Prism'` | `'prism.exe'` process name, or the ProgID `'Prism.Command'` | used for process lookup |
| `runtime.py:24` `VERIFIED_VERSION` | `('11.1.0', '110218')` | `('11.2.0', '346')` | **hard gate** — `locked()` raises `UNVERIFIED_VERSION` |
| `runtime.py:25` `CONTROL_ROOT` | `~/Library/Application Support/PrismMCP-Control` | `%LOCALAPPDATA%\PrismMCP\Control` | must stay outside the per-instance state dir |
| `runtime.py:397` default state | `~/Library/Application Support/PrismMCP` | `%LOCALAPPDATA%\PrismMCP\state` | |
| `runtime.py:75-83` `application_info()` | reads `Contents/Info.plist` | `GetFileVersionInfo` → `(11.2.0)`; build from the window title `\((\d+)\)$` | keep the same 6-key return shape |
| `archive.py:24` `VERIFIED_PRISM_VERSIONS` | `{"11.1.0.218"}` | `{"11.2.0.346"}` | **warning-only**, so not a blocker — but set it to silence the warning |
| `analysis_settings.py:40` `PRISM_WRITER_VERSION` | `'11.1.0.218'` | `'11.2.0.346'` | **hard gate** |
| `analysis_settings.py:300` | `writer.get('platform') != 'Mac'` | `not in ('Mac', 'Win')` or `== 'Win'` | **hard gate**; measured platform string is `"Win"` |
| `backend.py:94-97` colour schemes | `Contents/Resources/ColorSchemes/ColorSchemeIdentifiers.plist` | probe `ApplyColorScheme` or ship a static list | see R7 |
| `backend.py:147` `_configured()` | `~/.codex/config.toml` | return `False`, or read the client's own config | advisory only |

`analysis_settings.py` also needs one behavioural check: `os.link` on NTFS creates a hard link and
raises `FileExistsError` if the destination exists — same semantics as APFS, so the no-overwrite
publication and the `FileExistsError → TARGET_EXISTS` mapping at `:361-362` remain correct.

### 7.5 Seed strategy

The seed is the one artefact that must be *native*. Three options, in order of preference:

**Option A — regenerate from the Windows app (recommended).**
1. Open the upstream seed in Prism 11.2 Windows (it is `1-6-1` / `PCFFGRA4`, so it should open).
2. `File > Save As` to a new `.prism`. This rewrites `createdBy`/`modifiedBy` with
   `"platform": "Win"` and `"version": "11.2.0.346"`, and re-emits the FEN binary.
3. Verify with `prism_inspect` that `tables == 1`, `graphs == 1`, `analyses == 1`,
   `layouts == 0`, and `prism_version == "11.2.0.346"`.
4. Bundle the result; record its `sha256` in `capabilities()['template']`.

**Option B — build the seed from scratch with the ported `create_document`.**
The script path already produces exactly this family from *any* two-group input:
`DuplicateFamily` off data sheet 1 is not needed for a single table, so
`ClearTable` + `Import` + `RecalcAll` against a fresh Column document yields the same object graph.
Riskier because a fresh document's default family may not include a violin graph, which is the
whole point of the seed.

**Option C — reuse the macOS seed unchanged.** Format-compatible per §0.3, and Prism will normalise
the author block on first save. Acceptable as a stopgap, but it leaves `"platform": "Mac"` in the
template forever and leaves the FEN payload's provenance macOS. **Do not ship this as final.**

Whichever option is chosen, the *seed contract* to preserve is:
`1 table / 2 columns / 1 classic `PCFFGRA4` violin graph / 1 DESCRIPTIVE_STATISTICS analysis / 0 layouts`,
with `groups >= 3 observations each`.

### 7.6 Risk register

| ID | Risk | Severity | Evidence | Mitigation |
| --- | --- | --- | --- | --- |
| **R1** | Windows Prism refuses or silently mangles a macOS-authored seed | Medium | §0.3 shows format/magic parity, but no Windows open of the seed has been performed | Option A regeneration; gate on `prism_inspect` assertions before shipping |
| **R2** | **No `AXDocument` equivalent → dirty/open detection degrades from tri-state to a guess** | **High** | `windows()` derives `path` from `AXDocument` and `edited` from the `document actions` menu button (`runtime.py:98-113`); `_prepare` requires `edited is not False` | Do **not** default `edited` to `False`. Return `None` when unknown (the existing code already treats `None` as dirty). Derive "open" from UIA window titles (`Path(doc).name` substring) and "dirty" from a **`Save`-then-compare** probe or from an exclusive `os.rename` round-trip on the archive. Document the weaker guarantee honestly in `capabilities()`/`OPERATIONS.md` |
| **R3** | `GoTo D, 1` (comma) and quoted `OpenOutput "…"` may not parse on Windows | **High** | the on-disk probe failed at `Open output file Failed!`; GraphPad's own samples use `GoTo D 1` and unquoted `OpenOutput Results.txt` | Build the dispatch spike first (§7.8 M0) and test all 22 commands in one script. Fallbacks: emit `GoTo D 1` (space form); emit `OpenOutput <path>` unquoted when the path has no spaces, else `"…"`; as a last resort write the token to the log via `WText` and drop the separate `completed.txt` |
| **R4** | Modal / script-window detection misses on Windows → quarantine never arms | **High** | `native_script_windows()` keys on `AXModal` + the title `GraphPad Prism Script` + `^\d+% done$` | All three strings confirmed in `prism.exe`; implement the same predicate over UIA window titles plus `UIA_IsModalAttributeId`. Add `SetScriptDialogTitle "<unique>"` to each generated script so the dialog title is *ours* and unambiguous |
| **R5** | No Vision OCR → `annotate_layout` cannot locate its own inserted label | Medium (7 tools) | `native_ui.py:692-751` depends on `Vision`; `annotate` depends on `select_text` | Phase-3 problem only. Options: Windows.Media.Ocr via `winrt`/`pywinrt`; Tesseract; or drop `prism_annotate_layout` from the Windows contract and raise `NATIVE_ADAPTER_UNAVAILABLE` |
| **R6** | **Non-ASCII / CJK paths** | **High** | the workspace path itself is `D:\skill大全\…`; the probe's `SetPath` shows `skill??` | Never rely on the ANSI `SetPath`. Always emit full absolute paths in each command (`Open`, `Save`, `Import`, `OpenOutput`, `Export*`). Test explicitly with a CJK directory. If Prism's script reader is not UTF-8-clean, keep the runtime state dir ASCII (`%LOCALAPPDATA%`) and use short 8.3 paths (`GetShortPathNameW`) for script arguments — but then the *document* path must also be ASCII, which may be unacceptable; resolve before committing to a state-dir location |
| **R7** | Colour-scheme list has no Windows source | Low | no `ColorSchemeIdentifiers.plist` under `D:\Prism` | Ship a static list; verify each name with an `ApplyColorScheme` round-trip; on failure omit it from `capabilities()['color_schemes']` |
| **R8** | Version gate rejects everything | **High (trivial fix)** | `locked()` raises `UNVERIFIED_VERSION` unless `(version, build) == ('11.1.0','110218')` | Update `VERIFIED_VERSION` and `PRISM_WRITER_VERSION`; record the empirical basis in `VERIFICATION.md` |
| **R9** | `Prism.Command` COM is a dead end or a footgun | Low | `/Automation` + `OLE32` handler present, **no TypeLib** | Probe once behind a flag; do not build on it |
| **R10** | Multiple Prism processes / single-instance assumption | Medium | two `prism` processes observed simultaneously, both `Calculating` | `verify_running_application()` should accept ≥1 process but require **all** to be the configured exe; never assume exactly one. Dispatch through `ShellExecute` so Prism decides instance affinity |
| **R11** | WebView2 canvas is opaque to UIA, breaking selection/marquee flows | **High** for `compose_overlay_layout` | Prism 11.2 ships `Microsoft.Web.WebView2.*`, `WebView2Loader.dll`, and creates `%APPDATA%\…\EBWebView` | Treat marquee/group flows as Phase 3 and *optional*. The 20-tool headless contract does not need them |
| **R12** | `testzip()` CRC over every member on large archives is slow | Low | `archive.py:142` | Already bounded by `MAX_ARCHIVE_BYTES`; accept, or gate CRC behind `include_values` |
| **R13** | `fcntl` → `msvcrt` semantics differ on crash | Medium | `fcntl.flock` releases on process death | `msvcrt.locking` also releases on handle close/death for the locked region; lock **byte 0** of a `prism.lock` opened `a+b` after `seek(0)`. Prefer a named mutex (`CreateMutexW`) if any doubt — it is a 20-line ctypes wrapper and gives identical crash semantics |
| **R14** | The `.pzc` directory must be writable and Prism writes `<script>.log` there | Low | probe wrote `probe.log` beside `probe.pzc` | Upstream already uses a per-run `step-NN` directory; keep it and never share |
| **R15** | `%` doubling in `quote()` may be a macOS-only convention | Medium | `test_runtime.py:38-46` pins `%%`; GraphPad's card documents `%N`/`%F`/`%S` placeholders | Keep `%%`; test a path containing `%` in the M0 spike. If Windows takes a literal `%`, drop the doubling behind a single constant |

### 7.7 Minimum viable tool set that preserves the upstream contract

The decisive observation: **`backend._native_graph_adapter` already handles absent UI adapters
cleanly** (`backend.py:52-61`), raising `NATIVE_ADAPTER_UNAVAILABLE`, and that path is covered by
`test_native_graph_controls.py::test_missing_native_adapter_fails_structurally_without_dispatch`.
So a Windows port can ship a *complete, honest* contract without any UI automation at all.

**Phase 0 — dispatch spike (must be first).** One generated script exercising every command in
§3.10 against a copied seed, plus the completion-token round-trip. Success criterion: a
`completed.txt` whose content equals the token **and** a log ending `COMPLETE! No Errors.`, with
`working.prism` re-reading cleanly via `archive.read_project`. This single test de-risks R3, R4, R6,
R15 and most of R2.

**Phase 1 — headless contract, 20 tools, all scriptable:**

| Group | Tools |
| --- | --- |
| Diagnostics | `prism_capabilities`, `prism_discover`, `prism_operation_status`, `prism_request_cancellation`, `prism_recover` |
| Inspection | `prism_inspect`, `prism_read_table`, `prism_read_analysis` |
| Document lifecycle | `prism_open_document`, `prism_save_document`, `prism_close_document` |
| Creation / mutation | `prism_create_document`, `prism_add_table`, `prism_update_table`, `prism_recalculate`, `prism_create_layout`, `prism_configure_analysis` |
| Graph / export | `prism_format_graph`, `prism_export`, `prism_export_table` |

That is **20 of 27**, and it preserves: the seed contract, the two-group Column model, native
descriptive recalculation, native violin creation (via the seed family + `DuplicateFamily`), grid
layouts, title/axis/colour formatting, PDF/SVG/PNG export, exact CSV export, the revision CAS, the
operation lock, run records, quarantine, and evidence-based recovery. In short, **everything the
README advertises except direct graph styling.**

**Phase 2 — UI-backed, 7 tools (deferrable, independently gated):**

| Tool | UI dependency | Phase-2 feasibility |
| --- | --- | --- |
| `prism_format_native_graph` | `win_style.format_classic` | Hard — depends on dialog control identity, R11 |
| `prism_create_graph` | `win_style.create_summary` | Medium — one dialog, few controls |
| `prism_place_graph` | `win_style.place_graph` | Medium — `Insert Prism Graph` dialog |
| `prism_align_layout` | `win_style.align_all_graphs` | Medium — two menu commands + canvas focus |
| `prism_compose_overlay_layout` | marquee + group | **Hardest** — needs selection-rectangle detection (R5, R11) |
| `prism_resize_object` | `win_ui.resize` | Easy — one dialog, 2 fields |
| `prism_annotate_layout` | clipboard + OCR + position dialog | Hard — needs OCR (R5) |

Recommendation: ship `capabilities()` with the same `verified_mcp_tools` /
`component_verified_tools_requiring_standalone_acceptance` structure the upstream uses, populated
honestly per tool as each is accepted. That structure already exists and already communicates
partial verification correctly (`backend.py:118-128`).

### 7.8 Suggested implementation order

| Milestone | Deliverable | Exit criterion |
| --- | --- | --- |
| **M0** | `dispatch.py` + M0 spike script | token round-trip proven against real Prism 11.2 |
| **M1** | `errors.py`, `models.py`, `archive.py`, `cli.py` copied; `prism_inspect`/`read_*`/`discover` live | inspects the Windows sample `.prismt` files and a Windows-saved seed |
| **M2** | lock + operation record + recovery (`msvcrt` or named mutex) | `test_runtime.py` + `test_recovery.py` pass with a stubbed dispatcher |
| **M3** | `create_document` / `update_table` / `recalculate` / `add_table` / `create_layout` | full family created on Windows; summaries verified; publication atomic |
| **M4** | `format_graph` / `export` / `export_table` / save/open/close | PDF/SVG/PNG magic-byte clean; CSV byte-exact |
| **M5** | seed regenerated natively; `capabilities()` rewritten; docs rewritten | `prism_version` reports `11.2.0.346`, `platform: "Win"` |
| **M6** | `configure_analysis` with the two constant changes | parameter round-trip verified after a native recalculate |
| **M7+** | Phase-2 UI tools, one at a time, each with its own acceptance record | per-tool `verified_mcp_tools` entry |

### 7.9 Test strategy for the port

Reuse the upstream layering (§6.3) and change only the seams:

| Upstream test module | Windows disposition |
| --- | --- |
| `test_archive.py` | **verbatim** — plus parametrise over `D:\Prism\SampleData\**\*.prismt` as extra read-only fixtures (they are `1-6-1`, `PCFFGRA4`, `platform: Win`) |
| `test_backend_safety.py` | **verbatim** — all assertions are on models and verifiers |
| `test_analysis_settings.py` | verbatim except the two constants and the `'Mac'` fixture |
| `test_runtime.py` | port the state machine tests; replace the `subprocess.Popen(osascript)` fixture with a fake launcher that writes `run.log`/`completed.txt`. Keep `quote`/`decode_log`/lock tests |
| `test_recovery.py` | **verbatim** — pure filesystem/JSON |
| `test_placement.py` | drop or rewrite for `EnumDisplayMonitors` |
| `test_native_ui_*.py`, `test_native_style_contract.py`, `test_native_graph_controls.py`, `test_native_overlay_layout.py`, `test_native_update_preservation.py` | keep the *validation* tests (models, `_rtf`, `_canvas_ocr_rows`); replace the AX-string assertions with UIA equivalents per tool as each is ported |
| `test_mcp_failure_acceptance.py`, `test_mcp_analysis_differential.py` | keep as manual runners; re-baseline against Prism 11.2 |

Add three Windows-only tests that do not exist upstream:
1. **CJK path round-trip** — create, update, export under `D:\中文 目录\100% cohort\`.
2. **`%` and `"` in paths** — assert `path_arg` rejects `"` and that `%` survives as `%%`.
3. **Concurrent instance** — two Prism processes present; the lock still excludes and
   `verify_running_application()` still passes.

### 7.10 What cannot be verified without a licensed interactive Prism here

Stated plainly so the parent does not over-claim:

1. Whether Windows Prism **accepts** the macOS-authored seed and re-emits it faithfully (R1).
2. The **exact UIA control tree** of `Format Graph`, `Format Axes`, `Create New Graph`,
   `Place Graph on Layout`, `Position Text`, `Resize Graph` — control names, IDs, tab order and the
   dialog's fixed pixel geometry. Every constant in `_FONT_BUTTONS` and the `(821, 665)` dialog size
   is macOS-specific and will not transfer.
3. Whether **`GoTo D, 1`** (comma) parses, and whether **quoted `OpenOutput`** paths parse (R3).
4. Whether **`%%`** is the correct literal-percent escape on Windows (R15).
5. Whether **`CreateLog`** is required, optional, or harmful on Windows (the probe produced a log
   without it).
6. Whether `WVersion` needs a delimiter argument on Windows (the card shows `WVersion <;&>`; upstream
   emits it bare).
7. Whether Prism 11.2 writes **`formatVersion` `1-6-1`** for newly created documents (the samples
   are all `1-6-1`, but none were created by 11.2.0.346 specifically).
8. The **build number** `346` is only visible in the window title; there is no file-version field for
   it.
9. Whether the **`Prism.Command`** automation object exposes a usable command interface (R9).
10. Whether WebView2 canvas content is exposed to UIA at all (R11).
11. Whether `configure_analysis`'s parameter document is unchanged in 11.2 — the
    `$id`/`version`/`analysisClass` triple must be re-confirmed from a Windows-saved analysis.
12. The colour-scheme name list (R7).

---

## 8. Error-code catalogue (96 codes, 281 raise sites)

Grouped for porting triage. `B` = `backend.py`, `R` = `runtime.py`, `U` = `native_ui.py`,
`S` = `native_style.py`, `P` = `placement.py`, `A` = `analysis_settings.py`.

**Cross-platform, keep verbatim (66)** — these fire from models, archive validation, and
document-level verification, none of which touch an OS API:

`INVALID_ARGUMENT` (×30), `INVALID_PATH` (×8), `INVALID_DOCUMENT` (×3), `DOCUMENT_CHANGED` (×9),
`TARGET_EXISTS` (×6), `OUTPUT_EXISTS` (×2), `OBJECT_NOT_FOUND` (×3), `UNSAVED_CHANGES` (×3),
`CHECKPOINT_CHANGED` (×2), `DOCUMENT_OPEN` (×4), `PRECISION_OR_DATA_MISMATCH`, `WRONG_TABLE`,
`WRONG_TABLE_CHANGED` (×2), `COLUMN_MISMATCH`, `GROUP_LABEL_MISMATCH`, `UNEXPECTED_DATA_CHANGE` (×5),
`UNEXPECTED_OBJECT_COUNT` (×2), `UNEXPECTED_OBJECT_CHANGE`, `UNEXPECTED_ANALYSIS_CHANGE` (×3),
`UNEXPECTED_GRAPH_CHANGE`, `UNEXPECTED_GRAPH_COUNT`, `UNEXPECTED_LAYOUT_CHANGE`,
`UNEXPECTED_MEDIA_CHANGE`, `GRAPH_LINK_MISMATCH` (×4), `GRAPH_TITLE_EXISTS`,
`GRAPH_ALREADY_PLACED`, `LAYOUT_LINK_MISMATCH` (×12), `INVALID_LAYOUT_GRID`,
`UNSUPPORTED_LAYOUT_ORDER`, `UNSUPPORTED_LAYOUT_ALIGNMENT`, `INVALID_AXIS_RANGE`,
`MISSING_NATIVE_RESULTS` (×2), `STALE_NATIVE_RESULTS` (×4), `INVALID_NATIVE_RESULTS`,
`BROKEN_ANALYSIS_LINK`, `DUPLICATE_TABLE_NAME`, `UNSUPPORTED_STRUCTURE`,
`UNSUPPORTED_NATIVE_GRAPH` (×4), `UNSUPPORTED_NATIVE_LAYOUT`, `ANALYSIS_SETTINGS_MISMATCH` (×2),
`UNSUPPORTED_ANALYSIS_SETTINGS` (×5), `ARCHIVE_PRESERVATION_FAILED` (×2),
`ANNOTATION_NOT_VERIFIED` (×3), `IDEMPOTENCY_CONFLICT`, `PREVIOUS_OPERATION_FAILED`,
`OPERATION_FAILED`, `CANCELLED` (×3), `INVALID_EXPORT` (×3), `INVALID_RUN_ID`, `RUN_NOT_FOUND`,
`NATIVE_ADAPTER_UNAVAILABLE` (×2).

**Reimplemented with the Windows runtime (13)** — same codes, new mechanism:

`PRISM_BUSY` (R:232, R:408 — lock), `RECOVERY_REQUIRED` (×23 — quarantine; logic portable),
`RECOVERY_RECORD_FAILED`, `RECOVERED_UNVERIFIED_OPERATION`, `PRISM_TIMEOUT`, `PRISM_SCRIPT_ERROR`,
`PRISM_CLEANUP_TIMEOUT` (×4), `PRISM_CLEANUP_FAILED`, `MISSING_OUTPUT`, `STALE_OUTPUT`,
`APP_UNAVAILABLE`, `UNVERIFIED_VERSION`, `WRONG_APPLICATION`.

**macOS-only, no Windows analogue as written (17)** — reimplement or delete:

`CONTROL_TIMEOUT` (R:69), `CONTROL_UNAVAILABLE` (R:71, R:351), `PRISM_MODAL` (B:186, U:102 — keep the
code, change the detector), `FOCUS_LOST` (U:121), `UI_TARGET_MISMATCH` (×12),
`UNEXPECTED_DIALOG` (×6), `UI_DIALOG_NOT_CLOSED`, `UI_ACTION_NOT_DISPATCHED` (×2),
`UI_FORMAT_NOT_APPLIED` (×15), `UI_COLOR_NOT_APPLIED`, `UI_CLOSE_UNVERIFIED`,
`UI_SELECTION_NOT_APPLIED`, `UI_SELECTION_OVERLAP`, `UNSUPPORTED_SELECTION_FRAME` (×6),
`UNSUPPORTED_SYMBOL_PALETTE` (×5), `UNSUPPORTED_SCREENSHOT`, `UNSUPPORTED_UI_LAYOUT` (×2),
`UNSUPPORTED_UI_UNITS` (×2), `NO_BLANK_ANNOTATION_SPACE`, `TEXT_SELECTION_UNAVAILABLE` (×4),
`CLIPBOARD_CHANGED`, `UNSUPPORTED_GRAPH`, `DISPLAY_AMBIGUOUS`, `DISPLAY_IDENTITY_UNAVAILABLE` (×3),
`DISPLAY_POLICY_INVALID` (×3), `DISPLAY_UNAVAILABLE` (×3), `PLACEMENT_UNAVAILABLE` (×3),
`PLACEMENT_TRANSIENT` (×2), `NO_DOCUMENT_WINDOW`.

**Porting rule:** every one of these must still surface as `PrismError(code, message, **details)` so
that `capabilities()`, the CLI, and client-side error handling keep working unchanged. Adding
Windows-specific codes is fine; *renaming* or *removing* codes breaks the contract.

---

## 9. One-paragraph summary for a reader who reads nothing else

The upstream project never writes a `.prism` file itself. It composes a GraphPad Prism script
(`.pzc`), hands it to the Prism application, proves completion with an exact log tail plus a
per-run nonce, and then re-opens the resulting ZIP read-only to verify the science. Every one of the
22 script commands it uses exists in the Windows scripting language documented in
`D:\Prism\ScriptHelper.rtf`, the terminal log strings (`COMPLETE! No Errors.` /
`PROBLEM! Not completed because of error.`) are byte-identical in `prism.exe`, the archive format
`1-6-1` and the classic graph magic `PCFFGRA4` are what Windows Prism writes, and handing a `.pzc`
file to `prism.exe` is confirmed to execute it on this machine. Therefore: `archive.py`,
`models.py`, `errors.py` and `cli.py` copy verbatim, and `backend.py` needs exactly two edits — one
import line and the 13 in-function call sites that consume `windows()`; what must be rewritten is
the dispatch (Apple Event → `ShellExecute`), the global lock (`fcntl` → `msvcrt`/named mutex),
window enumeration (Accessibility → UI Automation, the highest-risk item
because macOS's `AXDocument`/`edited` tri-state has no clean Windows equivalent), and the entire
UI-automation layer (`native_ui.py`, `native_style.py`, `placement.py`), which serves only 7 of 27
tools and which `backend._native_graph_adapter` already handles gracefully when absent. A port can
therefore ship a complete, honest 20-tool contract with no UI automation at all, and add the
UI-dependent styling tools later, each gated behind its own acceptance record.

---

*End of analysis. Line references are to the upstream tree at `D:\skill大全\MCP\Prism-mcp`;
measurements are from `D:\Prism` on Windows, Prism 11.2.0 build 346.*



