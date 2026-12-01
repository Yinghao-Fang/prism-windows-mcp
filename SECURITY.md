# Security

## Scope

Prism Windows MCP is a local stdio server. It has no network listener, no hosted
service and no LLM backend. It launches the configured GraphPad Prism executable
and writes generated Prism scripts and operation records under the local state
directory.

It does not expose a generic shell, arbitrary script execution or arbitrary file
write tool. The only scripts it runs are composed by the backend.

## Data handling

- Operation records under `%LOCALAPPDATA%\PrismMCP\state` can contain document
  paths, observation values, diagnostics and output hashes. Review them before
  sharing.
- The bundled seed is a synthetic two-group document containing no user data.
- Prism itself may autosave, keep backups or contact its vendor services
  according to its own settings and license; this project does not change that.

## Reporting

Report a vulnerability privately to the repository maintainer rather than in a
public issue. Include the server version, the action attempted, and the smallest
synthetic document or script that reproduces it. Do not include licensed Prism
files or confidential datasets.
