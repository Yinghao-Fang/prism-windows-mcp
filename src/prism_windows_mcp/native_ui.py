"""Windows UI adapter boundary.

The macOS implementation controlled Prism through Accessibility and OCR. The
Windows port deliberately does not guess at dialog control identity for the
unverified classic-graph flows; those tools raise a structured error.
"""
from __future__ import annotations

from pathlib import Path

from .errors import PrismError

_MESSAGE = ('Native Prism UI control is not available on Windows in this release; '
            'the script-backed contract remains available.')


def _unavailable(name: str):
    raise PrismError('NATIVE_ADAPTER_UNAVAILABLE', _MESSAGE, adapter=name, platform='windows')


def close_saved_document(path: Path):
    _unavailable('close_saved_document')


def resize(path: Path, kind: str, width_inches: float, scale_text: bool = True):
    _unavailable('resize')


def annotate(path: Path, text: str, x_inches: float, y_inches: float, evidence: Path, *, **kwargs):
    _unavailable('annotate')
