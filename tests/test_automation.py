"""Tests for automation modules."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from automation.mouse import MouseController
from automation.keyboard import KeyboardController
from automation.window_manager import WindowManager, WindowInfo
from automation.input_controller import InputController


class TestMouseController:
    """Tests for mouse controller."""

    def test_mouse_creation(self):
        mouse = MouseController()
        assert mouse is not None

    def test_mouse_custom_speed(self):
        mouse = MouseController(speed=0.5, click_delay=0.2)
        assert mouse.speed == 0.5
        assert mouse.click_delay == 0.2

    def test_get_screen_size(self):
        mouse = MouseController()
        width, height = mouse.get_screen_size()
        assert width > 0
        assert height > 0

    def test_get_position(self):
        mouse = MouseController()
        x, y = mouse.get_position()
        assert isinstance(x, int)
        assert isinstance(y, int)


class TestKeyboardController:
    """Tests for keyboard controller."""

    def test_keyboard_creation(self):
        kb = KeyboardController()
        assert kb is not None

    def test_keyboard_custom_speed(self):
        kb = KeyboardController(typing_speed=0.1)
        assert kb.typing_speed == 0.1


class TestWindowManager:
    """Tests for window manager."""

    def test_window_manager_creation(self):
        wm = WindowManager()
        assert wm is not None

    def test_window_info_creation(self):
        win = WindowInfo(hwnd=12345, title="Test Window", class_name="TestClass")
        assert win.hwnd == 12345
        assert win.title == "Test Window"
        assert win.class_name == "TestClass"

    def test_get_active_title(self):
        wm = WindowManager()
        title = wm.get_active_title()
        assert isinstance(title, str)

    def test_is_chrome_active(self):
        wm = WindowManager()
        result = wm.is_chrome_active()
        assert isinstance(result, bool)

    def test_find_window(self):
        wm = WindowManager()
        result = wm.find_window("NonexistentWindow12345")
        assert result is None


class TestInputController:
    """Tests for unified input controller."""

    def test_input_controller_creation(self):
        controller = InputController()
        assert controller is not None
        assert controller.mouse is not None
        assert controller.keyboard is not None