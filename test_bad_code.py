"""
Test file with intentional bad practices for pre-commit hook testing.
"""

# Missing type hints
def process_user_data(user_input):
    # Poor variable naming
    x = user_input.strip()
    y = x.split(',')
    result = []
    
    # No validation - potential security issue
    for item in y:
        z = eval(item)  # CRITICAL: eval() is a security risk!
        result.append(z)
    
    return result


# Missing docstring and type hints
def get_config(key):
    config_dict = {
        'password': 'hardcoded_secret_123',  # CRITICAL: hardcoded secrets!
        'api_key': 'sk-1234567890abcdef',
        'db_url': 'postgres://root:password@localhost/db'
    }
    return config_dict.get(key)


# No error handling
def divide_numbers(a, b):
    return a / b  # No check for division by zero


# Overly complex function with poor readability
def process_list(lst):
    r = [x for x in lst if x > 5 and x < 100 and x % 2 == 0 and len(str(x)) < 3]
    return sorted(r, key=lambda k: k * 2)[::-1]


# Unused imports and variables
import os
import sys
from datetime import datetime

unused_var = "This is never used"
another_unused = [1, 2, 3]

def main():
    # Using global state (bad practice)
    global unused_var
    print("Hello World")

if __name__ == "__main__":
    main()
