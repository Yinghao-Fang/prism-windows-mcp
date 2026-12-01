"""Placement policy compatibility layer for Windows.

The macOS runtime verified that Prism windows stayed on their original display.
Windows has no equivalent policy in this port; the check is an explicit no-op
recorded in each operation step.
"""
from __future__ import annotations


def enforce() -> dict:
    return {'platform': 'windows', 'enforced': False,
            'reason': 'Display placement policy is not defined for this Windows build.'}
