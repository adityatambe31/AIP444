import sys
import os
import math
from typing import List

# Unused import above (sys, os)
# Missing return type annotation

def calculate_total(prices: List[float]) -> int:
    x = 0.0  # bad variable name
    for p in prices:  # bad variable name
        x += p
    return x  # wrong return type: says int but returns float

def get_user(db, id):
    # SQL injection vulnerability
    query = "SELECT * FROM users WHERE id = " + str(id)
    return db.execute(query)

def process_data(data):
    # Nested loop - O(n^2) performance issue
    results = []
    for i in data:
        for j in data:
            if i == j:
                results.append(i)
    return results

def main():
    # Hardcoded API key - critical security issue
    api_key = "sk-12345-abcde-secret-key"
    db_password = "admin123"

    # Using undefined variable math without importing it properly
    print(f"Value of pi is: {math.pi}")

    total = calculate_total([10.50, 20.00, 5.25])
    print(f"Total: {total}")

    # Writing sensitive data to a log file
    with open("debug.log", "w") as f:
        f.write(f"API Key: {api_key}")

if __name__ == "__main__":
    main()