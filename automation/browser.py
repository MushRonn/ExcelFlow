"""Chrome browser integration for AutoExcel.

Handles Chrome detection, launch, profile management, and navigation
to Excel Online.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path
from typing import Optional

import psutil

from config import (
    CHROME_PROFILE_NAME,
    CHROME_PROFILE_DIR,
    EXCEL_ONLINE_URL,
)


class ChromeManager:
    """Manages Chrome browser lifecycle for AutoExcel."""

    def __init__(self, profile_name: str = CHROME_PROFILE_NAME) -> None:
        self.profile_name = profile_name
        self.profile_dir = Path(CHROME_PROFILE_DIR)
        self._process: Optional[subprocess.Popen] = None
        self._chrome_path: Optional[str] = None

    def detect_chrome(self) -> Optional[str]:
        """Detect Chrome installation path on Windows."""
        # Common Chrome installation paths on Windows
        possible_paths = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.expanduser(r"~\AppData\Local\Google\Chrome\Application\chrome.exe"),
        ]

        for path in possible_paths:
            if os.path.isfile(path):
                self._chrome_path = path
                return path

        # Try using shutil.which
        chrome_cmd = shutil.which("chrome") or shutil.which("google-chrome") or shutil.which("chromium")
        if chrome_cmd:
            self._chrome_path = chrome_cmd
            return chrome_cmd

        return None

    def is_chrome_running(self) -> bool:
        """Check if any Chrome process is running."""
        for proc in psutil.process_iter(["name"]):
            try:
                name = proc.info["name"]
                if name and "chrome" in name.lower():
                    return True
            except (psutil.NoSuchProcess, psutil.AccessDenied):  # noqa: PERF203
                continue
        return False

    def launch(
        self,
        url: str = EXCEL_ONLINE_URL,
        headless: bool = False,
        new_profile: bool = True,
    ) -> Optional[subprocess.Popen]:
        """Launch Chrome with the AutoExcel profile.

        Returns the Popen process or None if launch failed.
        """
        chrome_path = self.detect_chrome()
        if not chrome_path:
            raise RuntimeError("Chrome not found on this system")

        # Ensure profile directory exists
        self.profile_dir.mkdir(parents=True, exist_ok=True)

        args = [chrome_path]

        if new_profile:
            args.extend([f"--user-data-dir={self.profile_dir}", f"--profile-directory={self.profile_name}"])

        if headless:
            args.extend(["--headless", "--no-sandbox", "--disable-gpu"])

        # Automation-friendly flags
        args.extend([
            "--disable-extensions",
            "--disable-popup-blocking",
            "--disable-translate",
            "--no-first-run",
        ])

        args.append(url)

        try:
            self._process = subprocess.Popen(args)
            return self._process
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError(f"Failed to launch Chrome: {exc}")

    def navigate_to(self, url: str) -> None:
        """Navigate Chrome to a URL by typing in the address bar."""
        from automation.keyboard import KeyboardController

        kb = KeyboardController()
        kb.hotkey("ctrl", "l")  # Focus address bar
        kb.type_text(url)
        kb.press_enter()

    def wait_for_load(self, timeout: float = 30.0) -> bool:
        """Wait for Chrome to finish loading a page."""
        import time

        start = time.time()
        while time.time() - start < timeout:
            if self.is_chrome_running():
                return True
            time.sleep(0.5)
        return self.is_chrome_running()

    def close(self) -> None:
        """Close the Chrome process managed by this instance."""
        if self._process:
            self._process.terminate()
            try:
                self._process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                self._process.kill()
            self._process = None

    def focus_window(self) -> bool:
        """Bring the Chrome window to the foreground."""
        import ctypes

        user32 = ctypes.windll.user32
        hwnd = user32.FindWindowW(None, "Chrome")
        if hwnd:
            user32.SetForegroundWindow(hwnd)
            return True
        return False