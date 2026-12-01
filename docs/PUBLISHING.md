# Publishing this MCP

This is a **local stdio MCP server**, the same distribution shape as common
`mcpServers` entries: a command the client launches, MCP over stdin/stdout, and a
schema of tools the AI can call. It controls a separately installed, licensed
GraphPad Prism. There is no hosted endpoint.

## What a user needs

1. Windows 10/11 x64.
2. GraphPad Prism 11.2.0 build 346, licensed and installed.
3. Python 3.12/3.13 and `uv` (or a prebuilt environment).
4. One `mcpServers` entry pointing at `uv --directory <repo> run prism-windows-mcp`
   or the installed console script.

The server finds Prism through `PRISM_MCP_APP`, the installer registry, or the
usual `Program Files\GraphPad\Prism*` locations.

## Pre-publish checklist

- [ ] Repository name and description: “GraphPad Prism 11.2 Windows MCP”.
- [ ] README screenshots or an exported figure (none are committed yet).
- [ ] `LICENSE` (MIT), `THIRD_PARTY_NOTICES.md`, `SECURITY.md`, `CONTRIBUTING.md`.
- [ ] `uv build` succeeds and the wheel installs in a fresh venv.
- [ ] `uv run pytest` passes on a machine without Prism (installed Prism checks skip).
- [ ] `initialize` + `tools/list` from the installed wheel returns 27 tools.
- [ ] No local paths, user names, observation data or Prism license material in
      committed files.
- [ ] Live acceptance re-run on the exact Prism build you claim.
- [ ] `docs/evidence` reviewed: raw evidence is ~16 MB. Keep it, trim it, or move
      it to a release asset / Git LFS. It is not needed at runtime.

## GitHub

`git` is not on PATH on the current build machine. On a normal machine:

```powershell
cd D:\skill大全\MCP\prism-windows-mcp
git init
git add .
git commit -m "Prism 11.2 Windows MCP 0.1.0"
git branch -M main
git remote add origin https://github.com/<owner>/prism-windows-mcp.git
git push -u origin main
```

Do not commit `.venv/`, `dist/` build output, `__pycache__/` or `.pytest_cache/`
(the `.gitignore` covers them). Release assets can carry the wheel and sdist.

## PyPI (optional)

```powershell
uv build
uv publish --token <pypi-token>
```

Or configure PyPI trusted publishing for a GitHub Actions release workflow. After
publication:

```json
{
  "mcpServers": {
    "prism-windows": {
      "command": "uvx",
      "args": ["prism-windows-mcp"]
    }
  }
}
```

Until then, users install from the repository:

```powershell
uv tool install "git+https://github.com/<owner>/prism-windows-mcp"
```

## Version policy

The server is pinned to `11.2.0` build `346` because that is the build on which
the native contract was accepted. The gate is deliberate: Prism's archive format
and script behavior are version-coupled.

A user with a nearby build can opt in:

```powershell
$env:PRISM_MCP_ALLOW_UNTESTED_VERSION = "1"
```

`prism_capabilities` then reports `version_gate: "untested_override"`. Archive
version checks still fail closed for an unknown `formatVersion`, and the seven
unported UI tools still fail closed. Do not advertise an untested build as
verified.

To claim a new build, change `VERIFIED_VERSION` in
`src/prism_windows_mcp/runtime.py`, `VERIFIED_PRISM_VERSIONS` in `archive.py` and
`PRISM_WRITER_VERSION`/`FORMAT_VERSION` in `analysis_settings.py`, then add a
dated live acceptance row in `docs/VERIFICATION.md`.

## Quality bar for a public release

- The wheel must work in a clean venv with no checkout (verified for 0.1.0).
- The offline suite must pass without Prism.
- `prism_capabilities` must describe the actual Windows limits, not the macOS
  upstream's verified list.
- A published claim must name the Prism build and the tool that was exercised.
