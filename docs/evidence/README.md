# Evidence index

Immutable records produced while reverse engineering and reconstructing this port. Each file is JSON or Markdown captured from the tool named in its folder; hashes and sizes are in [`MANIFEST.json`](MANIFEST.json).

## `rea/`

Static REA 7.0.0 evidence for the GraphPad Prism 11.2 Windows installation:

- `prism-pe-imports.json` — import table for `prism.exe`.
- `prism-pe-resources.json` — PE resource inventory.
- `prism-inspect-artifact.json` — artifact inventory and first observations.
- `uilib-managed-artifact.json` — managed identity of `UILib.dll`.
- `uilib-managed-members.json` + `uilib-members-evidence.json` — managed member summary and complete source Evidence.
- `install-desktop-application.json` + `install-evidence.json` — runtime-candidate inventory of the install directory.

Summary: [`../recognition/REA-EVIDENCE.md`](../recognition/REA-EVIDENCE.md).

## `craft-anything/`

Craft Anything 0.6.1 deep-mode analysis with builtin engines:

- `prism-triage.md` — first look at `prism.exe`.
- `prism-overview.md` — PE overview (50,000-function cap, strings, imports, instructions).
- `uilib-assembly.md` — `UILib.dll` managed assembly inventory.
- `prism-report.md` — generated investigation report.

Summary: [`../recognition/CRAFT-ANYTHING-EVIDENCE.md`](../recognition/CRAFT-ANYTHING-EVIDENCE.md).

## Why these are evidence

They are raw tool output, not prose summaries: they record what the tools observed about the installed application on this machine. The reconstruction decisions that depend on them are stated in [`../RECONSTRUCTION.md`](../RECONSTRUCTION.md) with pointers back to these files.
