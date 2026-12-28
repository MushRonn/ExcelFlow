# AutoExcel Bug Audit Report

**Date:** 2026-12-28  
**Project:** ExcelFlow / AutoExcel  
**Scope:** Static review of the current source and the newly added audit report. Tests and live OAuth were not rerun.

## Confirmed unresolved bugs

1. **Kilo OAuth actions are not implemented end to end.** The settings panel emits connect/disconnect actions, but `main.py` only logs them. It does not start the authorization flow, wait for the callback, exchange the code, or disconnect the provider.
2. **The selected provider is not used by tasks.** `create_agent()` does not pass the settings provider/model into `Agent`, and `Agent._plan()` constructs `Brain()` with defaults. Selecting Kilo or another provider in Settings therefore does not change task planning.
3. **Kilo OAuth redirect URIs differ within one authorization flow.** The authorization URL uses the initial redirect URI, while `wait_for_callback()` later assigns a dynamically selected port. The exchange then uses that new URI.
4. **Stored Kilo token metadata is incomplete.** Credential Manager persistence does not save `client_id` or the original token acquisition time. After restarting, refresh can lack its client ID and expiry is calculated from the new process start.
5. **The Kilo code imports `requests`, but `requirements.txt` does not declare it.** A clean installation can fail to import the Kilo OAuth/Gateway modules if no other dependency happens to install `requests` transitively.
6. **Two modules use `Optional` without importing it.** `ai/providers/base.py` and `excel/conditional_formatting.py` enable postponed annotations, so this does not cause an immediate import-time `NameError`; annotation introspection such as `typing.get_type_hints()` can still fail to resolve `Optional`.

These Kilo integration and packaging problems are tracked in [GitHub issue #1](https://github.com/MushRonn/ExcelFlow/issues/1). The issue remains open.

## Audit corrections

- The Gateway request does set `timeout=self.request_timeout` before calling `requests.request`; the previous audit's missing-timeout finding was incorrect.
- `except Exception` does not catch `KeyboardInterrupt` or `SystemExit` (those derive from `BaseException`). Broad catches may still hide unexpected application errors, but that claim was inaccurate.
- `pass` in abstract methods and exception classes is intentional and is not, by itself, a runtime bug.
- `KILO_API_KEY` is not required for the current OAuth design, so its absence from `.env.example` is not treated as a bug.

## Verification limits

The previous audit reported 144 passing tests, but that result was not independently rerun in this review. Live Kilo OAuth and GUI behavior were not verified.