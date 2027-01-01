# AutoExcel - Autonomous AI-Powered Excel Operator

AutoExcel is an autonomous desktop operator that controls Microsoft Excel Online through Google Chrome using actual mouse and keyboard interactions. It understands natural-language instructions and independently plans, executes, and verifies spreadsheet operations.

## Architecture

```
AutoExcel/
├── main.py                    # Application entry point
├── config.py                  # Configuration settings
├── requirements.txt           # Python dependencies
├── requirements-dev.txt       # Development dependencies
├── .env.example               # Environment variables template
├── .gitignore                 # Git ignore rules
├── README.md                  # This file
│
├── core/                      # Core agent and task management
│   ├── agent.py               # Autonomous agent (observe-plan-act-verify)
│   ├── task_manager.py        # Task creation and lifecycle
│   ├── task_state.py          # Task state tracking
│   ├── action_types.py        # Action type definitions
│   └── events.py              # Event bus system
│
├── ai/                        # AI brain and providers
│   ├── brain.py               # AI brain - interprets instructions
│   ├── planner.py             # Task planner
│   ├── memory.py              # Execution memory
│   ├── prompts.py             # AI prompt templates
│   └── providers/
│       ├── base.py            # Abstract AI provider
│       ├── claude.py          # Anthropic Claude provider
│       ├── gemini.py          # Google Gemini provider
│       ├── openai_provider.py # OpenAI-compatible provider
│       └── factory.py         # Provider factory
│
├── automation/                # Mouse and keyboard engine
│   ├── mouse.py               # Mouse controller
│   ├── keyboard.py            # Keyboard controller
│   ├── browser.py             # Chrome integration
│   ├── actions.py             # Action executor
│   ├── window_manager.py      # Window management
│   └── input_controller.py    # Unified input controller
│
├── vision/                    # Visual intelligence
│   ├── screenshot.py          # Screen capture (MSS)
│   ├── recognition.py         # Template matching (OpenCV)
│   ├── ocr.py                 # OCR text extraction
│   ├── screen_analyzer.py     # Screen state analysis
│   └── element_detector.py    # UI element detection
│
├── excel/                     # Excel Online operations
│   ├── navigation.py          # Workbook/worksheet navigation
│   ├── worksheets.py          # Worksheet management
│   ├── cells.py               # Cell operations
│   ├── formulas.py            # Formula engine
│   ├── formatting.py          # Spreadsheet formatting
│   ├── tables.py              # Table management
│   ├── conditional_formatting.py # Conditional formatting
│   ├── charts.py              # Chart creation
│   └── dashboard.py           # Dashboard builder
│
├── safety/                    # Safety and recovery
│   ├── controller.py          # Pause/resume controller
│   ├── emergency_stop.py      # Emergency stop (Ctrl+Alt+F12)
│   ├── focus_guard.py         # Chrome focus verification
│   ├── input_gate.py          # Input gating
│   ├── approvals.py           # Destructive operation approvals
│   └── action_validator.py    # Action validation
│
├── verification/              # Result verification
│   ├── observer.py            # Action verification
│   ├── error_detection.py     # Error detection
│   ├── formula_verifier.py    # Formula validation
│   ├── visual_verifier.py     # Visual state verification
│   └── recovery.py            # Error recovery
│
├── interface/                 # PySide6 desktop interface
│   ├── window.py              # Main window
│   ├── widgets.py             # Reusable widgets
│   ├── task_panel.py          # Task input and controls
│   ├── settings_panel.py      # Settings configuration
│   ├── log_panel.py           # Activity log
│   └── styles.py              # UI stylesheet
│
├── logs/                      # Log files and screenshots
└── tests/                     # Test suite
    ├── test_core.py
    ├── test_ai.py
    ├── test_automation.py
    ├── test_safety.py
    ├── test_vision.py
    ├── test_excel.py
    ├── test_verification.py
    └── test_integration.py
```

## Key Design Principles

1. **Actual Desktop Interaction**: All Excel operations are performed through visible mouse and keyboard events using PyAutoGUI. No APIs, DOM manipulation, or hidden JavaScript.

2. **Visual Intelligence**: The system sees what it's doing through MSS screenshots, OpenCV image processing, and OCR text extraction.

3. **Provider-Independent AI**: Supports Anthropic Claude, Google Gemini, and OpenAI-compatible models through a common interface.

4. **Safety First**: Emergency stop (Ctrl+Alt+F12), pause/resume (F8, intercepted via Windows low-level keyboard hook so Excel Online does not trigger Extend Selection), focus verification, and approval requirements for destructive operations.

5. **Observe-Plan-Act-Verify Loop**: The agent continuously observes screen state, plans actions, executes them, and verifies results.

## Installation

### Prerequisites

- Windows 10
- Python 3.12+
- Google Chrome installed
- Tesseract OCR installed (for OCR functionality)

### Setup

```bash
# Clone or navigate to the project directory
cd AutoExcel

# Install dependencies
pip install -r requirements.txt

# Copy environment template
copy .env.example .env

# Edit .env and add your AI provider API key(s)
# At least one of: ANTHROPIC_API_KEY, GEMINI_API_KEY, OPENAI_API_KEY
```

### AI Provider API Keys

You need an API key from at least one provider:

| Provider | API Key Source | Free Tier |
|----------|---------------|-----------|
| Anthropic Claude | https://console.anthropic.com | Paid API (separate from Claude Pro subscription) |
| Google Gemini | https://makersuite.google.com | Free tier available |
| OpenAI | https://platform.openai.com | Paid API (separate from ChatGPT Plus) |

**Important**: Consumer subscriptions (Claude Pro, ChatGPT Plus) do NOT include API access. You must sign up for the developer API platform separately.

## Usage

```bash
# Launch AutoExcel
python main.py
```

### Safety Hotkeys

- **Ctrl+Alt+F12**: Emergency stop - immediately halts all automation
- **F8**: Pause/resume automation (suppressed during active/paused tasks so Excel Online does not enter Extend Selection mode)

### Workflow

1. Launch AutoExcel
2. Configure your AI provider in Settings
3. Enter a natural-language instruction (e.g., "Create an employee attendance workbook")
4. Click "Start Task"
5. AutoExcel opens Chrome and navigates to Excel Online
6. Sign into Microsoft manually when prompted
7. AutoExcel autonomously creates the workbook
8. Monitor progress in the Activity Log
9. AutoExcel reports completion

## Testing

```bash
# Run all tests
python -m pytest tests/ -v

# Run specific test file
python -m pytest tests/test_safety.py -v
```

## Safety

- Destructive operations (deleting worksheets, clearing data) require user approval
- Emergency stop immediately prevents further automation events
- Chrome focus verification ensures input goes to the correct window
- No API keys or credentials are stored in logs
- Sensitive screenshots are excluded from version control

## Limitations

- Live Excel Online testing requires a Microsoft account and manual sign-in
- The AI provider requires a valid API key with billing enabled
- Visual recognition accuracy depends on screen resolution and browser zoom
- Some Excel Online UI elements may require visual calibration for specific screen configurations