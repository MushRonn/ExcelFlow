"""Settings panel for AutoExcel interface.

AI provider, model, API configuration, and automation preferences.
"""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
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
        self.provider_combo.addItems(["anthropic", "gemini", "kilo", "openai"])
        self.provider_combo.currentTextChanged.connect(self._on_provider_changed)
        provider_layout.addRow("Provider:", self.provider_combo)

        self.model_combo = QComboBox()
        self.model_combo.addItems([
            "claude-3-5-sonnet-20241022",
            "gemini-1.5-pro",
            "kilo-auto/kilo-claude-sonnet-4",
            "gpt-4o",
        ])
        provider_layout.addRow("Model:", self.model_combo)

        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("API key (or set via environment variable)")
        provider_layout.addRow("API Key:", self.api_key_input)

        # Kilo-specific OAuth controls (hidden unless Kilo is selected)
        self.kilo_widget = QWidget()
        kilo_layout = QHBoxLayout(self.kilo_widget)
        kilo_layout.setContentsMargins(0, 0, 0, 0)

        self.kilo_connect_button = QPushButton("Connect to Kilo Code")
        self.kilo_connect_button.setToolTip("Authenticate via OAuth 2.1 with Kilo Code")
        self.kilo_connect_button.clicked.connect(self._on_kilo_connect)
        kilo_layout.addWidget(self.kilo_connect_button)

        self.kilo_disconnect_button = QPushButton("Disconnect")
        self.kilo_disconnect_button.setToolTip("Revoke Kilo OAuth tokens and disconnect")
        self.kilo_disconnect_button.clicked.connect(self._on_kilo_disconnect)
        self.kilo_disconnect_button.setEnabled(False)
        kilo_layout.addWidget(self.kilo_disconnect_button)

        self.kilo_status_label = QLabel("Not connected")
        self.kilo_status_label.setStyleSheet("color: gray; font-style: italic;")
        kilo_layout.addWidget(self.kilo_status_label)

        kilo_layout.addStretch()

        provider_layout.addRow("Kilo OAuth:", self.kilo_widget)
        self.kilo_widget.setVisible(False)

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

    def _on_provider_changed(self, provider_name: str) -> None:
        """Handle provider selection change."""
        is_kilo = provider_name == "kilo"
        self.kilo_widget.setVisible(is_kilo)
        self.api_key_input.setVisible(not is_kilo)

        # Update model combo based on provider
        if is_kilo:
            self.model_combo.clear()
            self.model_combo.addItems([
                "kilo-auto/kilo-claude-sonnet-4",
                "kilo-auto/kilo-claude-haiku-3-5",
                "kilo-auto/kilo-gpt-5-mini",
            ])
        elif provider_name == "anthropic":
            self.model_combo.clear()
            self.model_combo.addItems([
                "claude-3-5-sonnet-20241022",
                "claude-3-5-haiku-20241022",
                "claude-3-opus-20240229",
            ])
        elif provider_name == "gemini":
            self.model_combo.clear()
            self.model_combo.addItems([
                "gemini-1.5-pro",
                "gemini-1.5-flash",
            ])
        elif provider_name == "openai":
            self.model_combo.clear()
            self.model_combo.addItems([
                "gpt-4o",
                "gpt-4o-mini",
                "gpt-3.5-turbo",
            ])

    def _on_kilo_connect(self) -> None:
        """Initiate Kilo OAuth connection."""
        self.settings_changed.emit({
            "action": "kilo_connect",
            "provider": "kilo",
        })

    def _on_kilo_disconnect(self) -> None:
        """Disconnect from Kilo."""
        self.settings_changed.emit({
            "action": "kilo_disconnect",
            "provider": "kilo",
        })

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
            "kilo_connected": self.kilo_connect_button.isEnabled() == False and self.kilo_disconnect_button.isEnabled(),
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

        # Update visibility for Kilo widget
        is_kilo = settings.get("provider", "anthropic") == "kilo"
        self.kilo_widget.setVisible(is_kilo)
        self.api_key_input.setVisible(not is_kilo)

        # Update Kilo connection state
        kilo_connected = settings.get("kilo_connected", False)
        self.kilo_connect_button.setEnabled(not kilo_connected)
        self.kilo_disconnect_button.setEnabled(kilo_connected)
        self.kilo_status_label.setText(
            "Connected" if kilo_connected else "Not connected"
        )
        self.kilo_status_label.setStyleSheet(
            "color: green; font-weight: bold;" if kilo_connected else "color: gray; font-style: italic;"
        )