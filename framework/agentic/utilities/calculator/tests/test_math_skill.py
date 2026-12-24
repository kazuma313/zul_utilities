"""Tests for the math calculator tool, without network access or a model.

    python -m pytest framework/agentic/utilities/calculator/tests -q -p no:cacheprovider
"""

import sys
from pathlib import Path

import pytest

pytest.importorskip("sympy")
pytest.importorskip("langchain_core")

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL.parent.parent))
from utilities.calculator.math_skill import math_calculator  # noqa: E402


def calculate(expression):
    return math_calculator.invoke({"expression": expression})


@pytest.mark.parametrize(
    ("expression", "answer"),
    [
        ("2 + 2", "4"),
        ("(3 + 5) * 12 / 4", "24"),
        ("sqrt(144)", "12"),
        ("2^10", "1024"),
        ("2x + 3x", "5*x"),
        ("pi*r^2", "pi*r**2"),
        ("sin(pi/2) + ln(E^2)", "3"),
        ("x^2 - 9 = 0", "Solutions for x: [-3, 3]"),
        ("solve 2x + 3 = 7", "Solutions for x: [2]"),
        ("15% of 340", "15.0% of 340.0 = 51.0"),
        ("mean of [4, 8, 15, 16, 23]", "mean([4.0, 8.0, 15.0, 16.0, 23.0]) = 13.2"),
    ],
)
def test_math_in_plain_notation_is_evaluated(expression, answer):
    assert calculate(expression) == answer


def test_python_code_in_the_expression_is_refused_and_never_runs(tmp_path):
    marker = tmp_path / "ran.txt"
    attempts = [
        f"__import__('pathlib').Path({str(marker)!r}).touch()",
        f"open({str(marker)!r}, 'w')",
        "(1).real",
        "x.func",
    ]

    for expression in attempts:
        assert calculate(expression).startswith("Could not evaluate")
    assert not marker.exists()


def test_builtins_are_out_of_reach_even_without_quotes():
    # With the default namespace this gives 42: chr
    # builds the string "42" and eval runs it.
    assert calculate("eval(chr(52) + chr(50))") != "42"
