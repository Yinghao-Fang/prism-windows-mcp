# Third-party notices

## Prism Native MCP (reference implementation)

This Windows port is derived from the MIT-licensed **Prism Native MCP** project
(`jdotc1/prism-native-mcp`), which targets GraphPad Prism 11.1 on macOS. The
package structure, native-object contract, archive verifier, analysis-settings
repack, operation runtime and recovery model are adapted from that project.

The upstream source is not redistributed as an executable and no Prism
executable, license or vendor archive is included here. The bundled seed was
created by the maintainer and normalized by GraphPad Prism 11.2 on Windows.

## Analysis tools used during reconstruction

- **REA (Reverse Engineer Anything)** 7.0.0, MIT-licensed, used as a local CLI
  for static PE and managed-assembly inspection. Evidence only; not a runtime
  dependency.
- **Craft Anything** 0.6.1, MIT/Apache-2.0, used in deep mode for target triage,
  PE overview and managed-assembly analysis. Evidence only; not a runtime
  dependency.
- **GraphPad Prism** 11.2.0.346 is a separately licensed commercial application.
  This project is independent and is not affiliated with or endorsed by
  GraphPad Software, LLC.

## Python dependencies

- `mcp` (MIT), `pydantic` (MIT), `psutil` (BSD-3-Clause), `pywin32` (PSF-2.0).
  Development: `pytest` (MIT), `hatchling` (MIT).

See each dependency's distribution for its complete license text.
