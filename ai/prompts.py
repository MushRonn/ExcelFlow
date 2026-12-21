"""Prompt templates for AutoExcel AI."""

PLANNING_PROMPT = """You are an expert at planning Excel Online automation tasks.

User instruction: {instruction}

Create a detailed execution plan as JSON with these fields:
- worksheets: list of worksheet names to create
- columns_per_sheet: dict mapping sheet name to list of column names
- formulas: list of formulas to enter with their target cells
- formatting: list of formatting actions
- charts: list of charts to create
- verification_steps: list of things to verify

Return only valid JSON, no markdown fences, no extra text."""

ACTION_PROMPT = """You are an autonomous Excel Online operator.

User instruction: {instruction}

Current screen observation: {observation}

Previous actions and results: {context}

Determine the next action. Return as JSON:
- type: action type
- target: target cell or element
- value: value to enter
- parameters: additional parameters
- complete: boolean
- description: human-readable description

Return only valid JSON, no markdown fences, no extra text."""

VERIFICATION_PROMPT = """Verify whether an action produced the expected result.

Action result: {action_result}
Expected: {expected}

Return JSON:
- verified: boolean
- reason: string
- suggested_correction: string or null

Return only valid JSON, no markdown fences, no extra text."""

FORMULA_PROMPT = """Generate an Excel formula for: {description}

Context: {context}

Return only the formula, starting with =, nothing else."""