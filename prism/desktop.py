"""Wayland clipboard and desktop notification helpers."""
from __future__ import annotations

import shutil
import subprocess
from typing import Callable


def _run(cmd: list[str], *, input_text: str | None = None) -> bool:
    try:
        subprocess.run(
            cmd,
            input=None if input_text is None else input_text.encode("utf-8"),
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        return True
    except (OSError, ValueError, subprocess.CalledProcessError):
        return False


def copy_to_clipboard(text: str, *, which: Callable[[str], str | None] = shutil.which) -> tuple[bool, str]:
    """Copy text with wl-copy on Wayland. Returns (ok, message)."""
    if which("wl-copy"):
        if _run(["wl-copy"], input_text=text):
            return True, "Copied final answer to the clipboard (wl-copy)."
        return False, "wl-copy failed; final answer was not copied."
    return False, "Clipboard copy skipped: wl-copy is not available."


def send_notification(
    title: str,
    body: str,
    *,
    which: Callable[[str], str | None] = shutil.which,
) -> tuple[bool, str]:
    if which("notify-send"):
        if _run(["notify-send", "--app-name=Prism", title, body]):
            return True, "Desktop notification sent."
        return False, "notify-send failed; no desktop notification was sent."
    return False, "Notification skipped: notify-send is not available."
