"""Contract tests that run without a licensed interactive Prism session."""
from __future__ import annotations

import json
import locale
import sys
from pathlib import Path

import pytest

from prism_windows_mcp import archive
from prism_windows_mcp.backend import Backend, TEMPLATE
from prism_windows_mcp.models import ColumnInput, GraphFormat, TableInput
from prism_windows_mcp.runtime import (application_info, decode_log, quote, script_encoding,
                                       native_script_windows, windows, _short_script_path)


def test_quote_doubles_percent_and_rejects_control_characters():
    assert quote(Path(r'C:\data\100% cohort.prism')) == r'"C:\data\100%% cohort.prism"'
    assert quote('plain') == '"plain"'
    with pytest.raises(Exception):
        quote('bad"quote')


def test_script_encoding_is_stable():
    encoding = script_encoding()
    assert encoding
    assert 'ASCII'.encode(encoding) == b'ASCII'


def test_decode_log_handles_utf8_utf16_and_ansi():
    assert decode_log(b'COMPLETE! No Errors.\r\n') == 'COMPLETE! No Errors.\r\n'
    assert decode_log('COMPLETE! No Errors.\r\n'.encode('utf-16')) == 'COMPLETE! No Errors.\r\n'
    try:
        ansi = '中文'.encode(script_encoding())
    except UnicodeEncodeError:
        return  # the runner's system code page cannot represent the sample
    assert '中文' in decode_log(ansi)


def test_application_info_pin_matches_installed_build():
    info = application_info()
    if not info['installed']:
        pytest.skip('GraphPad Prism is not installed on this machine')
    assert info['platform'] == 'windows'
    assert info['version'] == '11.2.0'
    assert info['build'] == '346'
    assert info['version_compatible'] is True


def test_untested_version_override_is_explicit(monkeypatch):
    from prism_windows_mcp import runtime
    monkeypatch.delenv('PRISM_MCP_ALLOW_UNTESTED_VERSION', raising=False)
    assert runtime.allows_untested_version() is False
    monkeypatch.setenv('PRISM_MCP_ALLOW_UNTESTED_VERSION', '1')
    assert runtime.allows_untested_version() is True


def test_seed_archive_contract():
    document = archive.read_project(TEMPLATE, include_values=True)
    assert document['format_version'] == '1-6-2'
    assert document['prism_version'] == '11.2.0.346'
    assert len(document['tables']) == 1
    assert len(document['graphs']) == 1
    assert len(document['analyses']) == 1
    assert document['layouts'] == []
    table = document['tables'][0]
    assert len(table['columns']) == 2
    assert all(len(column['values']) >= 3 for column in table['columns'])


def test_windows_observation_shape():
    for window in windows():
        assert set(window) >= {'title', 'edited', 'modal', 'path'}
        assert window['edited'] is None  # Windows exposes no reliable dirty flag
    assert isinstance(native_script_windows(), list)


def test_short_script_path_is_absolute_without_spaces():
    path = _short_script_path(Path(TEMPLATE))
    assert path.startswith('D:\\') or path[1:3] == ':\\'
    assert ' ' not in path


def test_table_format_derives_axis_from_observations():
    table = TableInput(name='Axis', units='mg', columns=[
        ColumnInput(label='A', values=[1.0, 2.0, 3.0]),
        ColumnInput(label='B', values=[2.0, 3.0, 4.0]),
    ])
    formatting = Backend._table_format(table)
    assert formatting.y_min < 1.0
    assert formatting.y_max > 4.0
    assert formatting.y_interval > 0
    assert formatting.title is None  # create/add flows supply the visible title


def test_server_registers_the_full_tool_contract():
    import prism_windows_mcp.server as server
    registry = server.mcp._tool_manager._tools
    names = set(registry)
    expected = {
        'prism_capabilities', 'prism_discover', 'prism_inspect', 'prism_read_table',
        'prism_read_analysis', 'prism_configure_analysis', 'prism_create_document',
        'prism_update_table', 'prism_format_graph', 'prism_export', 'prism_open_document',
        'prism_save_document', 'prism_close_document', 'prism_operation_status',
        'prism_request_cancellation', 'prism_recover', 'prism_add_table', 'prism_create_layout',
        'prism_recalculate', 'prism_export_table', 'prism_format_native_graph',
        'prism_create_graph', 'prism_place_graph', 'prism_align_layout',
        'prism_compose_overlay_layout', 'prism_resize_object', 'prism_annotate_layout',
    }
    assert expected <= names
    assert len(names) == 27


def test_capabilities_reports_windows_transport():
    value = Backend().capabilities()
    if not value['application']['installed']:
        pytest.skip('GraphPad Prism is not installed on this machine')
    assert value['application']['version_compatible'] is True
    assert value['version_gate'] in ('strict', 'untested_override')
    assert value['supported']['platform'] == 'windows'
    assert value['supported']['document_format'] == '1-6-2'
    assert value['template']['sha256']
    assert value['transport_notes']['native_ui']
