"""Contract tests for the core plugin seam.

A plugin is an installed entry point in the ``ashare.plugins`` group that
registers its own subcommand and sets ``plugin_run``.  The core must not load
market configuration for plugin commands.
"""

import pytest

import ashare.cli as core_cli
from ashare.shared import ConfigError


class _FakeEntryPoint:
    name = "demo"

    def load(self):
        def register(subparsers):
            parser = subparsers.add_parser("demo-plugin", help="测试插件")
            parser.set_defaults(plugin_run=lambda args: 7)

        return register


class _BrokenEntryPoint:
    name = "broken"

    def load(self):
        raise ImportError("插件依赖缺失")


def test_plugin_registers_subcommand_and_dispatches_without_market_config(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(core_cli, "_plugin_entry_points", lambda: [_FakeEntryPoint()])
    monkeypatch.chdir(tmp_path)

    parser = core_cli.build_parser()
    assert "demo-plugin" in parser._subparsers._group_actions[0].choices
    assert core_cli.main(["demo-plugin"]) == 7


def test_broken_plugin_registration_is_visible(monkeypatch):
    monkeypatch.setattr(core_cli, "_plugin_entry_points", lambda: [_BrokenEntryPoint()])

    with pytest.raises(ConfigError, match="broken"):
        core_cli.build_parser()
