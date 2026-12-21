"""Tests for Excel formula generation."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from excel.formulas import FormulaEngine


class TestFormulaEngine:
    """Tests for formula engine."""

    def test_engine_creation(self):
        engine = FormulaEngine()
        assert engine is not None

    def test_build_sum_formula(self):
        engine = FormulaEngine()
        formula = engine.build_formula("SUM", range="A1:A10")
        assert formula == "=SUM(A1:A10)"

    def test_build_average_formula(self):
        engine = FormulaEngine()
        formula = engine.build_formula("AVERAGE", range="B1:B10")
        assert formula == "=AVERAGE(B1:B10)"

    def test_build_if_formula(self):
        engine = FormulaEngine()
        formula = engine.build_formula(
            "IF",
            condition="A1>100",
            true_value='"High"',
            false_value='"Low"',
        )
        assert formula == '=IF(A1>100, "High", "Low")'

    def test_build_vlookup_formula(self):
        engine = FormulaEngine()
        formula = engine.build_formula(
            "VLOOKUP",
            lookup_value="A1",
            table_array="B1:C10",
            col_index="2",
        )
        assert "=VLOOKUP" in formula

    def test_build_xlookup_formula(self):
        engine = FormulaEngine()
        formula = engine.build_formula(
            "XLOOKUP",
            lookup_value="A1",
            lookup_array="B1:B10",
            return_array="C1:C10",
        )
        assert "=XLOOKUP" in formula

    def test_unknown_formula(self):
        engine = FormulaEngine()
        with pytest.raises(ValueError):
            engine.build_formula("UNKNOWN_FUNC", range="A1")

    def test_all_formula_templates(self):
        engine = FormulaEngine()
        expected_formulas = [
            "SUM", "AVERAGE", "COUNT", "COUNTA", "MAX", "MIN",
            "IF", "IFS", "SUMIF", "SUMIFS", "COUNTIF", "COUNTIFS",
            "VLOOKUP", "XLOOKUP", "INDEX", "MATCH", "IFERROR",
            "ROUND", "TODAY", "NOW", "TEXT", "CONCAT", "LEFT",
            "RIGHT", "MID",
        ]
        for name in expected_formulas:
            assert name in engine.FORMULAS