"""AutoExcel configuration settings."""

import os
from pathlib import Path

# Project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"
SCREENSHOTS_DIR = PROJECT_ROOT / "logs" / "screenshots"

# AI Provider settings
DEFAULT_PROVIDER = "anthropic"  # anthropic, gemini, kilo, openai
DEFAULT_MODEL_CLAUDE = "claude-3-5-sonnet-20241022"
DEFAULT_MODEL_GEMINI = "gemini-1.5-pro"
DEFAULT_MODEL_KILO = "kilo-auto/kilo-claude-sonnet-4"
DEFAULT_MODEL_OPENAI = "gpt-4o"

# API keys from environment
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
KILO_API_KEY = os.getenv("KILO_API_KEY", "")  # Not used for Kilo OAuth, kept for interface compatibility
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")

# Model parameters
MAX_TOKENS = 4096
TEMPERATURE = 0.3
TOP_P = 0.9

# Automation settings
TYPING_SPEED = 0.05  # seconds between keystrokes
MOUSE_SPEED = 1.0  # PyAutoGUI move duration
CLICK_DELAY = 0.5  # seconds after click
ACTION_TIMEOUT = 30  # seconds per action
RETRY_LIMIT = 3
SCREENSHOT_QUALITY = 80
TESSERACT_CMD = os.getenv("TESSERACT_CMD", "")

# Chrome settings
CHROME_PROFILE_NAME = "AutoExcel"
CHROME_PROFILE_DIR = str(PROJECT_ROOT / "chrome_profile")
EXCEL_ONLINE_URL = "https://www.office.com/launch/excel"

# Safety settings
EMERGENCY_STOP_KEY = "ctrl+alt+f12"
PAUSE_RESUME_KEY = "ctrl+alt+f11"
FAILSAFE_ENABLED = True

# Ensure directories exist
LOGS_DIR.mkdir(parents=True, exist_ok=True)
SCREENSHOTS_DIR.mkdir(parents=True, exist_ok=True)