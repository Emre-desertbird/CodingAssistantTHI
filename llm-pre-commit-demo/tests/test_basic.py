"""
Basic tests for the demo project.
"""

import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '..'))

from src.utils import calculate_average, validate_input

def test_calculate_average():
    """Test average calculation."""
    assert calculate_average([1, 2, 3, 4, 5]) == 3.0
    assert calculate_average([]) == 0
    assert calculate_average([10]) == 10.0

def test_validate_input():
    """Test input validation."""
    assert validate_input("123") == True
    assert validate_input("45.67") == True
    assert validate_input("abc") == False
    assert validate_input("") == False

if __name__ == "__main__":
    test_calculate_average()
    test_validate_input()
    print("All tests passed!")