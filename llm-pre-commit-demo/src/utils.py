"""
Utility functions for the demo project.
"""

def calculate_average(numbers):
    """
    Calculate the average of a list of numbers.
    """
    if not numbers:
        return 0
    return sum(numbers) / len(numbers)

def validate_input(input_string):
    """
    Validate if input can be converted to a number.
    """
    try:
        float(input_string)
        return True
    except ValueError:
        return False