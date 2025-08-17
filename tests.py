from functions.run_python import run_python_file

if __name__ == "__main__":
    print("Test 1: run main.py without args")
    print(run_python_file("calculator", "main.py"))
    print()

    print("Test 2: run main.py with expression '3 + 5'")
    print(run_python_file("calculator", "main.py", ["3 + 5"]))
    print()

    print("Test 3: run tests.py inside calculator")
    print(run_python_file("calculator", "tests.py"))
    print()

    print("Test 4: try running file outside working directory")
    print(run_python_file("calculator", "../main.py"))
    print()

    print("Test 5: run non-existent file")
    print(run_python_file("calculator", "nonexistent.py"))
    print()
