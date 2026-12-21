"""Settings panel for AutoExcel interface.

AI provider, model, API configuration, and automation preferences.
"""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QLabel, QComboBox, QLineEdit, QGroupBox, QFormLayout,
    QCheckBox, QSpinBox, QDoubleSpinBox,
)


class SettingsPanel(QWidget):
    """Panel for application settings."""

    settings_changed = Signal(dict)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        # AI Provider group
        provider_group = QGroupBox("AI Provider")
        provider_layout = QFormLayout(provider_group)

        self.provider_combo = QComboBox()
        self.provider_combo.addItems(["anthropic", "gemini", "openai"])
        provider_layout.addRow("Provider:", self.provider_combo)

        self.model_combo = QComboBox()
        self.model_combo.addItems([
            "claude-3-5-sonnet-20241022",
            "gemini-1.5-pro",
            "gpt-4o",
        ])
        provider_layout.addRow("Model:", self.model_combo)

        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("API key (or set via environment variable)")
        provider_layout.addRow("API Key:", self.api_key_input)

        self.validate_button = QPushButton("Validate Connection")
        self.validate_button.clicked.connect(self._on_validate)
        provider_layout.addRow(self.validate_button)

        layout.addWidget(provider_group)

        # Automation preferences group
        automation_group = QGroupBox("Automation Preferences")
        automation_layout = QFormLayout(automation_group)

        self.typing_speed = QDoubleSpinBox()
        self.typing_speed.setRange(0.01, 1.0)
        self.typing_speed.setValue(0.05)
        self.typing_speed.setSingleStep(0.01)
        automation_layout.addRow("Typing speed (s/char):", self.typing_speed)

        self.mouse_speed = QDoubleSpinBox()
        self.mouse_speed.setRange(0.1, 5.0)
        self.mouse_speed.setValue(1.0)
        self.mouse_speed.setSingleStep(0.1)
        automation_layout.addRow("Mouse speed:", self.mouse_speed)

        self.action_timeout = QSpinBox()
        self.action_timeout.setRange(5, 120)
        self.action_timeout.setValue(30)
        automation_layout.addRow("Action timeout (s):", self.action_timeout)

        self.retry_limit = QSpinBox()
        self.retry_limit.setRange(1, 10)
        self.retry_limit.setValue(3)
        automation_layout.addRow("Retry limit:", self.retry_limit)

        layout.addWidget(automation_group)

        # Browser settings group
        browser_group = QGroupBox("Browser Settings")
        browser_layout = QFormLayout(browser_group)

        self.chrome_profile = QLineEdit()
        self.chrome_profile.setText("AutoExcel")
        browser_layout.addRow("Chrome profile:", self.chrome_profile)

        layout.addWidget(browser_group)

        # Safety group
        safety_group = QGroupBox("Safety")
        safety_layout = QVBoxLayout(safety_group)

        self.emergency_stop_cb = QCheckBox("Enable emergency stop (Ctrl+Alt+F12)")
        self.emergency_stop_cb.setChecked(True)
        safety_layout.addWidget(self.emergency_stop_cb)

        self.pause_resume_cb = QCheckBox("Enable pause/resume (Ctrl+Alt+F11)")
        self.pause_resume_cb.setChecked(True)
        safety_layout.addWidget(self.pause_resume_cb)

        self.focus_guard_cb = QCheckBox("Require Chrome focus")
        self.focus_guard_cb.setChecked(True)
        safety_layout.addWidget(self.focus_guard_cb)

        layout.addWidget(safety_group)

        layout.addStretch()

    def _on_validate(self) -> None:
        provider = self.provider_combo.currentText()
        api_key = self.api_key_input.text().strip()
        # Emit signal for validation
        self.settings_changed.emit({
            "provider": provider,
            "model": self.model_combo.currentText(),
            "api_key": api_key,
        })

    def get_settings(self) -> dict:
        return {
            "provider": self.provider_combo.currentText(),
            "model": self.model_combo.currentText(),
            "api_key": self.api_key_input.text().strip(),
            "typing_speed": self.typing_speed.value(),
            "mouse_speed": self.mouse_speed.value(),
            "action_timeout": self.action_timeout.value(),
            "retry_limit": self.retry_limit.value(),
            "chrome_profile": self.chrome_profile.text(),
            "emergency_stop": self.emergency_stop_cb.isChecked(),
            "pause_resume": self.pause_resume_cb.isChecked(),
            "focus_guard": self.focus_guard_cb.isChecked(),
        }

    def set_settings(self, settings: dict) -> None:
        self.provider_combo.setCurrentText(settings.get("provider", "anthropic"))
        self.model_combo.setCurrentText(settings.get("model", "claude-3-5-sonnet-20241022"))
        self.api_key_input.setText(settings.get("api_key", ""))
        self.typing_speed.setValue(settings.get("typing_speed", 0.05))
        self.mouse_speed.setValue(settings.get("mouse_speed", 1.0))
        self.action_timeout.setValue(settings.get("action_timeout", 30))
        self.retry_limit.setValue(settings.get("retry_limit", 3))
        self.chrome_profile.setText(settings.get("chrome_profile", "AutoExcel"))
        self.emergency_stop_cb.setChecked(settings.get("emergency_stop", True))
        self.pause_resume_cb.setChecked(settings.get("pause_resume", True))
        self.focus_guard_cb.setChecked(settings.get("focus_guard", True))