"""Tests for the shared failure-artifact helper (Task 1)."""

import logging
import re
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from playwright.async_api import Error as PlaywrightError

from cmp_automation.diagnostics import capture_failure_artifact, resolve_logs_dir

_STAGE_RE = re.compile(r"^failure_auth_token_\d{8}T\d{6}Z_\d+\.png$")


class _Page:
    """Minimal page double recording screenshot calls."""

    def __init__(self, screenshot_side_effect=None):
        self.url = "https://ep.iotcc.telkomsel.com/cas/login?ticket=TGT-secret"
        if screenshot_side_effect is not None:
            self.screenshot = AsyncMock(side_effect=screenshot_side_effect)
        else:
            self.screenshot = AsyncMock(side_effect=self._write_png)
        self.inner_text = AsyncMock(return_value="leaked body")
        self.text_content = AsyncMock(return_value="leaked body")

    @staticmethod
    async def _write_png(path: str) -> None:
        Path(path).write_bytes(b"\x89PNG\r\n\x1a\n")


@pytest.mark.asyncio
async def test_creates_timestamped_unique_screenshot(tmp_path: Path):
    """A UTC-timestamped, stage-named PNG is written and the path returned."""
    page = _Page()

    first = await capture_failure_artifact(
        page, logs_dir=tmp_path, stage="auth_token", category="token_page_missing"
    )
    second = await capture_failure_artifact(
        page, logs_dir=tmp_path, stage="auth_token", category="token_page_missing"
    )

    assert first is not None and second is not None
    assert first != second  # distinct UTC timestamps, no overwrite
    assert _STAGE_RE.match(first.name), first.name
    assert first.exists()
    assert first.parent == tmp_path
    page.screenshot.assert_awaited()


@pytest.mark.asyncio
async def test_logs_only_allowlisted_safe_fields(tmp_path: Path, caplog):
    """Only allow-listed keys are logged; raw URLs and secrets never appear."""
    page = _Page()
    details = {
        "stage": "auth_token",
        "category": "token_page_missing",
        "url_category": "cas-login",
        "inputs": 2,
        "passwords": 1,
        "buttons": 1,
        # The following must all be dropped, never logged:
        "url": "https://ep.iotcc.telkomsel.com/cas/login?ticket=TGT-secret",
        "exception": "boom token=SECRET123",
        "body_text": "OTP 999999",
        "form_values": "username=admin&password=hunter2",
        "cookies": {"session": "abc"},
    }

    with caplog.at_level(logging.INFO, logger="cmp_automation.diagnostics"):
        path = await capture_failure_artifact(
            page,
            logs_dir=tmp_path,
            stage="auth_token",
            category="token_page_missing",
            details=details,
        )

    assert path is not None
    text = caplog.text
    assert "auth_token" in text
    assert "token_page_missing" in text
    assert "cas-login" in text
    # No secret-bearing values or raw URL ever reach the log.
    assert "SECRET123" not in text
    assert "TGT-secret" not in text
    assert "hunter2" not in text
    assert "999999" not in text
    assert "body_text" not in text
    assert "form_values" not in text
    assert "cookies" not in text


@pytest.mark.asyncio
async def test_screenshot_failure_returns_none_and_logs_safe_category(tmp_path: Path, caplog):
    """A failing screenshot returns None and logs only a safe capture-failure line."""
    page = _Page(screenshot_side_effect=PlaywrightError("page closed token=SECRET123"))

    with caplog.at_level(logging.WARNING, logger="cmp_automation.diagnostics"):
        result = await capture_failure_artifact(
            page, logs_dir=tmp_path, stage="auth_token", category="token_page_missing"
        )

    assert result is None
    assert "SECRET123" not in caplog.text
    assert "page closed" not in caplog.text
    assert "capture" in caplog.text.lower()


@pytest.mark.asyncio
async def test_never_raises_on_page_text_read(tmp_path: Path):
    """The helper never reads page text/HTML and never raises."""

    class _Boom:
        url = "https://ep.iotcc.telkomsel.com/"

        async def screenshot(self, **_kwargs):
            raise RuntimeError("disk full")

        async def inner_text(self):
            raise AssertionError("must not read page text")

        async def text_content(self):
            raise AssertionError("must not read page text")

    result = await capture_failure_artifact(
        _Boom(), logs_dir=tmp_path, stage="export_download", category="download_failed"
    )
    assert result is None


def test_resolve_logs_dir_prefers_configured(tmp_path: Path):
    """A configured logs_dir is used verbatim."""

    class _Cfg:
        logs_dir = tmp_path / "configured"
        excel_output_dir = tmp_path / "reports"

    assert resolve_logs_dir(_Cfg()) == tmp_path / "configured"


def test_resolve_logs_dir_falls_back_to_excel_output(tmp_path: Path):
    """Without logs_dir the CLI fallback (excel_output_dir / 'logs') is used."""

    class _Cfg:
        logs_dir = None
        excel_output_dir = tmp_path / "reports"

    assert resolve_logs_dir(_Cfg()) == tmp_path / "reports" / "logs"
