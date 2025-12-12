# This file contains intentional bad practices that should be caught by pre-commit hook

import os

def get_user_data(user_id):
    # SQL injection vulnerability - hardcoded query with string formatting
    query = "SELECT * FROM users WHERE id = '%s'" % user_id
    return execute_query(query)

def process_password(pwd):
    # Storing password in plain text
    password = pwd
    with open("passwords.txt", "w") as f:
        f.write(password)
    return password

def unsafe_eval():
    # Using eval with user input - security risk
    user_input = input("Enter command: ")
    result = eval(user_input)
    return result

class DataHandler:
    def __init__(self):
        # Hardcoded credentials
        self.api_key = "sk-1234567890abcdef"
        self.db_password = "admin123"
    
    def connect(self):
        # No error handling
        connection = create_connection(self.db_password)
        return connection

def divide_numbers(a, b):
    # Division without checking for zero
    return a / b

# Global mutable default argument
def add_to_list(item, lst=[]):
    lst.append(item)
    return lst

if __name__ == "__main__":
    # Bare except clause
    try:
        unsafe_eval()
    except:
        pass
