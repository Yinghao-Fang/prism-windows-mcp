# Contributing

## Ground rules

1. Prism performs the science. Do not replace native calculations, graph
   rendering or document creation with a Python reimplementation.
2. Do not weaken archive verification to make a test pass. Add a newly observed
   non-scientific field to the known set only with evidence and a test.
3. Keep the terminal-evidence contract: `COMPLETE! No Errors.` and the per-run
   token must both match before a mutation is considered successful.
4. Mutations require a closed target on Windows; never infer a clean state from
   a window title.
5. UI-dialog tools stay explicit `NATIVE_ADAPTER_UNAVAILABLE` stubs until a real
   Windows implementation is measured and verified.

## Development

```powershell
uv sync
uv run pytest
uv run prism-windows capabilities
```

Live acceptance (needs a licensed Prism and a scratch path):

```powershell
$env:PRISM_MCP_LIVE = "1"
$env:PRISM_MCP_LIVE_TARGET = "D:\prism-test\acceptance.prism"
uv run pytest tests/test_live_acceptance.py -s
```

## Pull requests

- Keep changes scoped; explain which Prism build and Windows version you tested.
- Include a test for new behavior. Offline tests must pass without Prism.
- Do not add generated `dist/`, `.venv/` or large binary evidence to commits.
- Update `docs/CAPABILITIES.md` and `docs/VERIFICATION.md` when behavior changes.
