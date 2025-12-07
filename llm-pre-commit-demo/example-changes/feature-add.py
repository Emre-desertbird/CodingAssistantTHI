"""
Example feature addition with potential issues for LLM review.
"""

def poorly_written_function(data): 
    # This function has several issues for the LLM to catch
    result = []
    for i in range(len(data)):
        result.append(data[i] * 2)  # Inefficient iteration
    
    # Unused variable
    temp = "this is not used" 
    
    # No return type hint 
    return result 

def another_function(c,b):  # Missing spaces in parameters
    if c>b:  # Missing spaces around operator
        return True
    else:
        return False