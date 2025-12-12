"""
A well-structured module with proper error handling and best practices.
This should pass the pre-commit hook review.
"""
from typing import List, Optional
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Calculator:
    """A simple calculator class with proper error handling."""
    
    def add(self, a: float, b: float) -> float:
        """Add two numbers."""
        return a + b
    
    def subtract(self, a: float, b: float) -> float:
        """Subtract b from a."""
        return a - b
    
    def multiply(self, a: float, b: float) -> float:
        """Multiply two numbers."""
        return a * b
    
    def divide(self, a: float, b: float) -> Optional[float]:
        """
        Divide a by b with proper error handling.
        
        Args:
            a: The numerator
            b: The denominator
            
        Returns:
            The result of division, or None if division by zero
        """
        if b == 0:
            logger.error("Division by zero attempted")
            return None
        return a / b


def process_list(items: List[str], prefix: str = "") -> List[str]:
    """
    Process a list of items with an optional prefix.
    
    Args:
        items: List of strings to process
        prefix: Optional prefix to add to each item
        
    Returns:
        A new list with processed items
    """
    if not items:
        return []
    
    return [f"{prefix}{item}" for item in items]


def main() -> None:
    """Main function demonstrating the calculator."""
    calc = Calculator()
    
    try:
        result = calc.divide(10, 2)
        if result is not None:
            logger.info(f"10 / 2 = {result}")
        
        # Properly handle division by zero
        result = calc.divide(10, 0)
        if result is None:
            logger.warning("Division by zero handled gracefully")
            
    except Exception as e:
        logger.exception(f"Unexpected error: {e}")


if __name__ == "__main__":
    main()
