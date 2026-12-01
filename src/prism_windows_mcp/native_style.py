"""Windows native-dialog adapters are not implemented in this release.

The script contract covers creation, mutation, layout composition, formatting
and export without UI Automation. These entry points stay importable so the
backend reports a structured capability error instead of an import failure.
"""
from __future__ import annotations

from pathlib import Path

from .errors import PrismError

_MESSAGE = ('Native Prism dialog control is not available on Windows in this release; '
            'use the script-backed tools (format_graph, create_layout, export) instead.')


def _unavailable(name: str):
    raise PrismError('NATIVE_ADAPTER_UNAVAILABLE', _MESSAGE, adapter=name, platform='windows')


def format_classic(path: Path, labels: list[str], style: dict):
    _unavailable('format_classic')


def place_graph(path: Path, graph_index: int, graph_title: str, x_inches: float,
                y_inches: float, scale_percent: int = 100):
    _unavailable('place_graph')


def align_all_graphs(path: Path, axes: list[str]):
    _unavailable('align_all_graphs')


def compose_overlay_layout(path: Path, panels: list[dict], evidence: Path):
    _unavailable('compose_overlay_layout')


def annotate_text(path: Path, text: str, x_inches: float, y_inches: float, evidence: Path, *, **kwargs):
    _unavailable('annotate_text')


def create_summary(path: Path):
    _unavailable('create_summary')
