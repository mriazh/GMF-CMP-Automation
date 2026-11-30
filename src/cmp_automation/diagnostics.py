"""Shared failure-artifact capture for login and export/download failures.

Captures a private, UTC-timestamped screenshot under the resolved logs
directory and emits a sanitized, allow-listed log summary when a CMP login or
export/download step fails. The capture is best-effort: it never raises and
never masks the original workflow exception.

Safety boundary
---------------
Only the allow-listed ``details`` keys (plus ``stage``/``category``) are ever
logged. Raw URLs, query strings, fragments, page text/HTML, form values,
cookies, OTPs, credentials, and raw exception strings are never read or
recorded. The screenshot itself is the only page-derived artifact and is
written with restrictive permissions where the platform supports it.
"""

import logging
import os
import shutil
import time
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from playwright.async_api import Page

logger = logging.getLogger(__name__)

# Only these detail keys are ever logged. Anything else (raw URLs, exception
# text, page text, form values, cookies, ...) is dropped before logging.
_ALLOWED_DETAIL_KEYS = frozenset(
    {
        "url_category",
        "inputs",
        "passwords",
        "buttons",
        "forms",
        "grids",
        "windows",
        "dialogs",
        "body_children",
        "selector_present",
        "selector_visible",
        "requests",
    }
)

# File mode for the private screenshot: owner read/write only.
_PRIVATE_FILE_MODE = 0o600
_PRIVATE_DIR_MODE = 0o700

# Monotonic counter appended to filenames so repeated failures in the same
# second never overwrite each other.
_SEQUENCE = 0


def resolve_logs_dir(config: Any) -> Path:
    """Resolve the logs directory using the same fallback as the CLI.

    ``config.logs_dir`` when set, otherwise ``config.excel_output_dir / "logs"``
    (the CLI's ``setup_logging`` fallback). The result is expanded and resolved
    so callers get an absolute path.
    """
    configured = getattr(config, "logs_dir", None)
    if configured is not None:
        base = Path(configured)
    else:
        base = Path(config.excel_output_dir) / "logs"
    return base.expanduser().resolve()


def _sanitize_details(
    details: Mapping[str, str | int | bool | None],
) -> dict[str, str | int | bool]:
    """Keep only allow-listed keys with scalar values; drop everything else."""
    safe: dict[str, str | int | bool] = {}
    for key, value in details.items():
        if key not in _ALLOWED_DETAIL_KEYS:
            continue
        if isinstance(value, bool) or isinstance(value, int | str):
            safe[key] = value
    return safe


def _restrict_permissions(path: Path) -> None:
    """Best-effort tighten of file permissions; ignore unsupported platforms."""
    try:
        os.chmod(path, _PRIVATE_FILE_MODE)
    except (OSError, NotImplementedError):
        pass


async def capture_failure_artifact(
    page: Page,
    *,
    logs_dir: Path,
    stage: str,
    category: str,
    details: Mapping[str, str | int | bool | None] | None = None,
    source_screenshot: Path | None = None,
) -> Path | None:
    """Capture a timestamped failure screenshot and log a sanitized summary.

    When ``source_screenshot`` is given (an already-captured image_dir error
    screenshot), it is copied into ``logs_dir`` instead of taking a second
    screenshot - the page is screenshotted at most once per failure. Returns
    the artifact path on success, or ``None`` if the capture failed. Never
    raises: a capture failure is logged with a safe category only and the
    caller's original exception is left untouched.
    """
    safe_details = _sanitize_details(details or {})
    timestamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    # A per-process counter guarantees distinct filenames even when two
    # failures land in the same wall-clock second (no overwrite).
    global _SEQUENCE
    _SEQUENCE += 1
    target_dir = Path(logs_dir)
    filename = f"failure_{stage}_{timestamp}_{_SEQUENCE}.png"
    target = target_dir / filename

    try:
        target_dir.mkdir(parents=True, exist_ok=True)
        _restrict_dir_permissions(target_dir)
        if source_screenshot is not None:
            shutil.copyfile(source_screenshot, target)
        else:
            await page.screenshot(path=str(target))
        _restrict_permissions(target)
    except Exception:
        # Never mask the real failure: log only a safe category, no raw error.
        logger.warning(
            "Failure artifact capture failed (stage=%s, category=%s, error=%s)",
            stage,
            category,
            "capture_error",
        )
        return None

    logger.info(
        "Failure artifact captured: stage=%s category=%s file=%s details=%s",
        stage,
        category,
        filename,
        safe_details,
    )
    return target


def _restrict_dir_permissions(directory: Path) -> None:
    """Best-effort tighten of the directory permissions; ignore failures."""
    try:
        os.chmod(directory, _PRIVATE_DIR_MODE)
    except (OSError, NotImplementedError):
        pass
