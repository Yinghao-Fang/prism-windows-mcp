"""Live acceptance against a licensed GraphPad Prism 11.2 installation.

Run only when a scratch document is acceptable:

    $env:PRISM_MCP_LIVE = "1"
    $env:PRISM_MCP_LIVE_TARGET = "D:\\prism-test\\acceptance.prism"
    uv run pytest tests/test_live_acceptance.py -s

The test creates a document from the bundled seed, inspects it, exports PDF/SVG/PNG,
updates a table and closes the document. It never touches an existing document
unless it is the configured target.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest

from prism_windows_mcp.backend import Backend, project
from prism_windows_mcp.models import ColumnInput, TableInput

pytestmark = pytest.mark.skipif(os.environ.get('PRISM_MCP_LIVE') != '1',
                                reason='set PRISM_MCP_LIVE=1 to run native acceptance')

TARGET = Path(os.environ.get('PRISM_MCP_LIVE_TARGET', r'D:\prism-test\acceptance.prism'))
EXPORT = TARGET.with_name(TARGET.stem + '-export')


def test_create_inspect_export_update_and_close():
    target = TARGET
    if target.exists():
        target.unlink()
    shutil.rmtree(EXPORT, ignore_errors=True)
    tables = [TableInput(name='Acceptance', units='a.u.', columns=[
        ColumnInput(label='Control', values=[1.0, 2.0, 3.0, 4.0]),
        ColumnInput(label='Treated', values=[2.0, 3.5, 4.5, 6.0]),
    ])]
    backend = Backend()
    created = backend.create_document(str(target), tables, layout=True)
    assert created['document']['format_version'] == '1-6-2'
    document = project(target)
    assert len(document['tables']) == 1
    assert len(document['graphs']) == 1
    assert len(document['layouts']) == 1
    exported = backend.export(str(target), str(EXPORT), ['pdf', 'svg', 'png'])
    suffixes = {Path(item['path']).suffix for item in exported['exports']}
    assert suffixes == {'.pdf', '.svg', '.png'}
    updated = backend.update_table(str(target), document['tables'][0]['id'], TableInput(
        name='Acceptance', units='a.u.', columns=[
            ColumnInput(label='Control', values=[1.5, 2.5, 3.5, 4.5]),
            ColumnInput(label='Treated', values=[2.5, 4.0, 5.0, 6.5]),
        ]))
    assert all(item['exact_numeric_match'] for item in updated['observation_precision'])
    backend.close_document(str(target))
