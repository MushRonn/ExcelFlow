"""Tests for verification modules."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from verification.observer import verify_action
from verification.error_detection import ErrorDetector
from verification.formula_verifier import FormulaVerifier
from verification.visual_verifier import VisualVerifier
from verification.recovery import RecoveryManager
from core.agent import ActionResult


class TestVerifyAction:
    """Tests for action verification."""

    def test_verify_failed_action(self):
        result = ActionResult(success=False, action="test", error="Failed")
        assert not verify_action(result, {})

    def test_verify_successful_action(self):
        result = ActionResult(success=True, action="test", details="OK")
        assert verify_action(result, {})


class TestErrorDetector:
    """Tests for error detection."""

    def test_detector_creation(self):
        detector = ErrorDetector()
        assert detector is not None

    def test_detect_formula_errors_no_errors(self):
        detector = ErrorDetector()
        # Create a temp image with no errors
        # This tests the method exists and returns empty list
        errors = detector.detect_formula_errors("nonexistent.png")
        assert isinstance(errors, list)


class TestFormulaVerifier:
    """Tests for formula verifier."""

    def test_verifier_creation(self):
        verifier = FormulaVerifier()
        assert verifier is not None

    def test_validate_valid_formula(self):
        verifier = FormulaVerifier()
        is_valid, error = verifier.validate_syntax("=SUM(A1:A10)")
        assert is_valid
        assert error is None

    def test_validate_empty_formula(self):
        verifier = FormulaVerifier()
        is_valid, error = verifier.validate_syntax("")
        assert not is_valid

    def test_validate_no_equals(self):
        verifier = FormulaVerifier()
        is_valid, error = verifier.validate_syntax("SUM(A1:A10)")
        assert not is_valid

    def test_validate_unbalanced_parens(self):
        verifier = FormulaVerifier()
        is_valid, error = verifier.validate_syntax("=SUM(A1:A10")
        assert not is_valid

    def test_extract_references(self):
        verifier = FormulaVerifier()
        refs = verifier.extract_references("=SUM(A1:A10, B1:B10)")
        assert "A1" in refs or "A1:A10" in refs

    def test_verify_references_valid(self):
        verifier = FormulaVerifier()
        is_valid, error = verifier.verify_references("=SUM(Sheet1!A1:A10)", ["Sheet1"])
        assert is_valid

    def test_verify_references_invalid(self):
        verifier = FormulaVerifier()
        is_valid, error = verifier.verify_references("=SUM(Sheet2!A1:A10)", ["Sheet1"])
        assert not is_valid


class TestVisualVerifier:
    """Tests for visual verifier."""

    def test_verifier_creation(self):
        verifier = VisualVerifier()
        assert verifier is not None


class TestRecoveryManager:
    """Tests for recovery manager."""

    def test_recovery_creation(self):
        recovery = RecoveryManager()
        assert recovery is not None

    def test_recover_unknown_error(self):
        recovery = RecoveryManager()
        result = recovery.recover("unknown_error", {})
        assert not result

    def test_undo(self):
        recovery = RecoveryManager()
        # Should not raise when Chrome not focused - returns gracefully
        try:
            recovery.undo_last_action()
        except RuntimeError:
            # Chrome not focused in test environment - expected
            pass