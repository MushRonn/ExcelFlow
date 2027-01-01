"""Pause/resume mechanism for AutoExcel.

Triggered by the F8 key using a Windows low-level keyboard hook
(WH_KEYBOARD_LL) that intercepts and suppresses F8 while AutoExcel is
active or paused so Excel Online does not enter Extend Selection mode.
"""

from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes
from typing import Callable, Optional


# Win32 hook & message constants
_WH_KEYBOARD_LL = 13
_WM_KEYDOWN = 0x0100
_WM_KEYUP = 0x0101
_WM_SYSKEYDOWN = 0x0104
_WM_SYSKEYUP = 0x0105
_WM_QUIT = 0x0012
_LLKHF_INJECTED = 0x10

# Win32 virtual-key codes
_VK_SHIFT = 0x10
_VK_CONTROL = 0x11
_VK_MENU = 0x12
_VK_LWIN = 0x5B
_VK_RWIN = 0x5C
_VK_F8 = 0x77


class _KBDLLHOOKSTRUCT(ctypes.Structure):
    """Win32 KBDLLHOOKSTRUCT for WH_KEYBOARD_LL notifications."""

    _fields_ = [
        ("vkCode", wintypes.DWORD),
        ("scanCode", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


_HOOKPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM)


def _is_modifier_held() -> bool:
    """Return True if Ctrl, Alt, Shift, or Win is currently held on Windows."""
    if sys.platform != "win32":
        return False
    user32 = ctypes.windll.user32
    return bool(
        (user32.GetAsyncKeyState(_VK_CONTROL) & 0x8000)
        or (user32.GetAsyncKeyState(_VK_MENU) & 0x8000)
        or (user32.GetAsyncKeyState(_VK_SHIFT) & 0x8000)
        or (user32.GetAsyncKeyState(_VK_LWIN) & 0x8000)
        or (user32.GetAsyncKeyState(_VK_RWIN) & 0x8000)
    )


def _configure_win32_hook_api(user32, kernel32) -> None:
    """Configure argtypes/restype for Win32 low-level keyboard hook APIs."""
    user32.SetWindowsHookExW.argtypes = [ctypes.c_int, _HOOKPROC, wintypes.HINSTANCE, wintypes.DWORD]
    user32.SetWindowsHookExW.restype = wintypes.HHOOK

    user32.CallNextHookEx.argtypes = [wintypes.HHOOK, ctypes.c_int, wintypes.WPARAM, wintypes.LPARAM]
    user32.CallNextHookEx.restype = ctypes.c_ssize_t

    user32.UnhookWindowsHookEx.argtypes = [wintypes.HHOOK]
    user32.UnhookWindowsHookEx.restype = wintypes.BOOL

    user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
    user32.GetMessageW.restype = wintypes.BOOL

    user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.TranslateMessage.restype = wintypes.BOOL

    user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
    user32.DispatchMessageW.restype = ctypes.c_ssize_t

    user32.PostThreadMessageW.argtypes = [wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
    user32.PostThreadMessageW.restype = wintypes.BOOL

    kernel32.GetCurrentThreadId.argtypes = []
    kernel32.GetCurrentThreadId.restype = wintypes.DWORD


class PauseController:
    """Controls pause/resume state for the automation engine."""

    def __init__(
        self,
        hotkey: str = "f8",
        should_capture: Optional[Callable[[], bool]] = None,
    ) -> None:
        self.hotkey = hotkey
        self._paused = False
        self._lock = threading.Lock()
        self._pause_event = threading.Event()
        self._pause_event.set()  # not paused by default
        self._callbacks: list[Callable[[bool], None]] = []
        self._should_capture: Callable[[], bool] = should_capture or (lambda: True)

        # Low-level hook state
        self._listener_thread: Optional[threading.Thread] = None
        self._notifier_thread: Optional[threading.Thread] = None
        self._hook_handle: Optional[int] = None
        self._hook_proc: Optional[_HOOKPROC] = None
        self._hook_thread_id: Optional[int] = None
        self._hook_ready = threading.Event()
        self._hook_installed = False
        self._hook_error: Optional[str] = None
        self._running = False
        self._f8_held = False
        self._f8_suppressed_down = False
        self._last_f8_event_time: float = 0.0
        self._pending_toggles = 0
        self._toggle_event = threading.Event()
        self._event_logger: Optional[Callable[[str], None]] = None

    def set_event_logger(self, logger: Optional[Callable[[str], None]]) -> None:
        """Optional diagnostic logger for low-level F8 hook events."""
        self._event_logger = logger

    @property
    def hook_installed(self) -> bool:
        return self._hook_installed

    @property
    def hook_error(self) -> Optional[str]:
        return self._hook_error

    def set_capture_predicate(self, predicate: Callable[[], bool]) -> None:
        """Set a predicate controlling when F8 should be intercepted/suppressed."""
        with self._lock:
            self._should_capture = predicate

    def is_paused(self) -> bool:
        with self._lock:
            return self._paused

    def pause(self) -> None:
        """Pause automation."""
        with self._lock:
            self._paused = True
        self._pause_event.clear()
        self._notify(True)

    def resume(self) -> None:
        """Resume automation."""
        with self._lock:
            self._paused = False
        self._pause_event.set()
        self._notify(False)

    def toggle(self) -> None:
        """Toggle pause state."""
        if self.is_paused():
            self.resume()
        else:
            self.pause()

    def wait_if_paused(self) -> None:
        """Block if currently paused."""
        self._pause_event.wait()

    def register_callback(self, callback: Callable[[bool], None]) -> None:
        """Register a callback invoked with the new paused state."""
        self._callbacks.append(callback)

    def handle_key_event(
        self,
        vk_code: int,
        w_param: int,
        flags: int = 0,
        modifier_held: Optional[bool] = None,
    ) -> bool:
        """Evaluate a low-level keyboard event.

        Returns True if the event must be suppressed (blocked from reaching
        Excel Online or other applications), or False to pass it through.
        """
        if vk_code != _VK_F8:
            return False

        # Never intercept synthetic/injected F8 events
        if flags & _LLKHF_INJECTED:
            return False

        is_down = w_param in (_WM_KEYDOWN, _WM_SYSKEYDOWN)
        is_up = w_param in (_WM_KEYUP, _WM_SYSKEYUP)
        if not (is_down or is_up):
            return False

        now = time.monotonic()
        logger = self._event_logger

        if is_up:
            was_suppressed = self._f8_suppressed_down
            self._f8_held = False
            self._f8_suppressed_down = False
            self._last_f8_event_time = now
            if logger:
                logger(f"RAW F8 UP (wParam={hex(w_param)}, flags={hex(flags)}, suppressed={was_suppressed})")
            return was_suppressed

        # Ignore modifier chords such as Ctrl+F8, Alt+F8, Shift+F8, Win+F8
        if modifier_held is None:
            modifier_held = _is_modifier_held()
        if modifier_held:
            if logger:
                logger(f"RAW F8 DOWN ignored (modifier held, wParam={hex(w_param)}, flags={hex(flags)})")
            return False

        # Repeated keydown while F8 is already held: suppress without re-toggling.
        # Safety recovery: if a previous WM_KEYUP was lost (e.g., laptop Fn/firmware),
        # a quiet gap >= 0.75s exceeds Windows auto-repeat delay, so treat it as a
        # brand-new press instead of permanently locking out F8.
        if self._f8_held:
            gap = now - self._last_f8_event_time
            if gap < 0.75:
                self._last_f8_event_time = now
                if logger:
                    logger(f"RAW F8 DOWN suppressed (held repeat, gap={gap:.3f}s)")
                return self._f8_suppressed_down
            if logger:
                logger(f"RAW F8 DOWN resetting stale _f8_held (gap={gap:.3f}s, missed WM_KEYUP?)")
            self._f8_held = False
            self._f8_suppressed_down = False

        # Only capture/suppress F8 when AutoExcel is in a capturable state
        try:
            capture = bool(self._should_capture())
        except Exception:  # noqa: BLE001
            capture = False

        if not capture:
            if logger:
                logger(f"RAW F8 DOWN passed through (should_capture=False)")
            return False

        self._f8_held = True
        self._f8_suppressed_down = True
        self._last_f8_event_time = now
        with self._lock:
            self._pending_toggles += 1
        self._toggle_event.set()
        if logger:
            logger(f"RAW F8 DOWN suppressed & queued toggle (wParam={hex(w_param)}, flags={hex(flags)})")
        return True

    def start_listener(self) -> None:
        """Install the Windows low-level keyboard hook for F8."""
        with self._lock:
            if self._running:
                return
            self._running = True
            self._hook_ready.clear()
            self._hook_installed = False
            self._hook_error = None
            self._f8_held = False
            self._f8_suppressed_down = False
            self._last_f8_event_time = 0.0
            self._pending_toggles = 0
            self._toggle_event.clear()

            self._notifier_thread = threading.Thread(
                target=self._toggle_loop,
                name="PauseToggleNotifier",
                daemon=True,
            )
            self._notifier_thread.start()

            self._listener_thread = threading.Thread(
                target=self._listen,
                name="PauseHotkeyHook",
                daemon=True,
            )
            self._listener_thread.start()

        self._hook_ready.wait(timeout=1.0)

    def stop_listener(self) -> None:
        """Remove the low-level keyboard hook and stop listener threads cleanly."""
        with self._lock:
            self._running = False
            thread_id = self._hook_thread_id
            listener = self._listener_thread
            notifier = self._notifier_thread
            self._listener_thread = None
            self._notifier_thread = None
            self._hook_thread_id = None

        self._toggle_event.set()

        if sys.platform == "win32" and thread_id:
            try:
                ctypes.windll.user32.PostThreadMessageW(thread_id, _WM_QUIT, 0, 0)
            except Exception:  # noqa: BLE001
                pass

        if listener is not None and listener is not threading.current_thread():
            listener.join(timeout=1.0)
        if notifier is not None and notifier is not threading.current_thread():
            notifier.join(timeout=1.0)

        self._hook_installed = False
        self._f8_held = False
        self._f8_suppressed_down = False

    def _toggle_loop(self) -> None:
        """Run pause/resume callbacks off the low-level hook thread."""
        while self._running:
            self._toggle_event.wait(timeout=0.2)
            if not self._running:
                break
            while self._running:
                with self._lock:
                    if self._pending_toggles <= 0:
                        self._toggle_event.clear()
                        break
                    self._pending_toggles -= 1
                self.toggle()

    def _listen(self) -> None:
        """Install WH_KEYBOARD_LL and run a dedicated Win32 message loop."""
        if sys.platform != "win32":
            self._hook_error = "WH_KEYBOARD_LL is only supported on Windows"
            self._hook_ready.set()
            return

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        _configure_win32_hook_api(user32, kernel32)

        def _low_level_proc(n_code: int, w_param: int, l_param: int) -> int:
            try:
                if n_code >= 0 and l_param:
                    kb = ctypes.cast(l_param, ctypes.POINTER(_KBDLLHOOKSTRUCT)).contents
                    if self.handle_key_event(kb.vkCode, w_param, kb.flags):
                        return 1  # Suppress F8 before Excel Online receives it
            except Exception:  # noqa: BLE001
                pass
            return user32.CallNextHookEx(self._hook_handle, n_code, w_param, l_param)

        # Keep strong reference to prevent GC while hook is active
        self._hook_proc = _HOOKPROC(_low_level_proc)
        self._hook_thread_id = kernel32.GetCurrentThreadId()

        hook = user32.SetWindowsHookExW(_WH_KEYBOARD_LL, self._hook_proc, None, 0)
        if not hook:
            err_code = ctypes.GetLastError()
            self._hook_error = f"SetWindowsHookExW failed (error={err_code})"
            self._hook_installed = False
            self._hook_thread_id = None
            self._hook_ready.set()
            return

        self._hook_handle = hook
        self._hook_installed = True
        self._hook_ready.set()

        try:
            msg = wintypes.MSG()
            while self._running:
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            try:
                user32.UnhookWindowsHookEx(hook)
            except Exception:  # noqa: BLE001
                pass
            self._hook_handle = None
            self._hook_installed = False
            self._hook_proc = None
            self._hook_thread_id = None

    def _notify(self, paused: bool) -> None:
        for callback in list(self._callbacks):
            try:
                callback(paused)
            except Exception:  # noqa: BLE001
                pass