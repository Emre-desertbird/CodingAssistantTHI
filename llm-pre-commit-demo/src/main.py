from utils import calculate_average, validate_input
"""
Main application entry point for the demo project.
"""

def main():
    """Main function demonstrating basic functionality."""
    print("Welcome to the LLM Pre-commit Demo!")
    
    numbers = [1, 2, 3, 4, 5]
    average = calculate_average(numbers)
    
    print(f"Average of {numbers}: {average}")
    
    # Test input validation
    user_input = input("Enter a number: ")
    if validate_input(user_input):
        print(f"Valid input: {user_input}")
    else:
        print("Invalid input - please enter a number")

if __name__ == "__main__":
    main()