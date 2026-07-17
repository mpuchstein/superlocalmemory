# Copyright (c) 2026 Varun Pratap Bhardwaj / Qualixar
# Licensed under AGPL-3.0-or-later - see LICENSE file
# Part of SuperLocalMemory V3

"""Regression test: ``daemon_request`` must present the configured SLM API key.

The auth middleware applies ``check_api_key(is_write=True)`` to every REST
write with no loopback exemption, so once ``<data_root>/api_key`` exists the
daemon's own write-through client (MCP ``remember`` → POST ``/remember``)
401s. ``daemon_request`` swallows the HTTPError into ``None`` and the MCP
client reports "Canonical daemon is temporarily unavailable" — writes are
silently broken exactly when auth is configured as documented.
"""

from __future__ import annotations

import json
import urllib.request


def test_daemon_request_sends_configured_api_key(tmp_path, monkeypatch):
    monkeypatch.setenv("SLM_DATA_DIR", str(tmp_path))
    (tmp_path / "api_key").write_text("test-key-123\n", encoding="utf-8")

    from superlocalmemory.cli import daemon as d

    # Route resolution through the legacy path with a fixed port — the request
    # construction under test is identical for descriptor-owned daemons.
    monkeypatch.setattr(d, "read_descriptor", lambda: None)
    monkeypatch.setattr(d, "descriptor_path", lambda: tmp_path / "daemon.json")
    monkeypatch.setattr(d, "_verified_legacy_health", lambda: {"_legacy_port": 8765})

    captured: dict = {}

    class _Resp:
        def read(self):
            return json.dumps({"ok": True}).encode()

    def _fake_urlopen(req, timeout):
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        return _Resp()

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    out = d.daemon_request("POST", "/remember", {"content": "x"})
    assert out == {"ok": True}
    assert captured["headers"].get("x-slm-api-key") == "test-key-123"


def test_daemon_request_omits_header_without_key_file(tmp_path, monkeypatch):
    monkeypatch.setenv("SLM_DATA_DIR", str(tmp_path))

    from superlocalmemory.cli import daemon as d

    monkeypatch.setattr(d, "read_descriptor", lambda: None)
    monkeypatch.setattr(d, "descriptor_path", lambda: tmp_path / "daemon.json")
    monkeypatch.setattr(d, "_verified_legacy_health", lambda: {"_legacy_port": 8765})

    captured: dict = {}

    class _Resp:
        def read(self):
            return json.dumps({"ok": True}).encode()

    def _fake_urlopen(req, timeout):
        captured["headers"] = {k.lower(): v for k, v in req.header_items()}
        return _Resp()

    monkeypatch.setattr(urllib.request, "urlopen", _fake_urlopen)

    assert d.daemon_request("POST", "/remember", {"content": "x"}) == {"ok": True}
    assert "x-slm-api-key" not in captured["headers"]
