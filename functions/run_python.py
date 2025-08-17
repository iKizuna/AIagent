import os
import subprocess
from google.genai import types

# Define the schema for the function
schema_run_python_file = types.FunctionDeclaration(
    name="run_python_file",
    description="Execute Python files with optional arguments, constrained to the working directory. The file must be a valid Python file (.py) and must exist in the specified directory.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="The directory to read the file from, relative to the working directory. If not provided, uses the working directory itself.",
            ),
            "args": types.Schema(
                    type=types.Type.ARRAY,
                    items=types.Schema(type=types.Type.STRING),
                    description="Optional list of command-line arguments to pass to the Python file.",
            ),
        },
        required=["file_path"],  # must always specify a Python file
    ),
)

def run_python_file(working_directory, file_path, args=[]):
    try:
        # Absolute paths
        abs_working_dir = os.path.abspath(working_directory)
        abs_file_path = os.path.abspath(os.path.join(working_directory, file_path))

        # 1️ Restrict to working directory
        if not abs_file_path.startswith(abs_working_dir):
            return f'Error: Cannot execute "{file_path}" as it is outside the permitted working directory'

        # 2️ Check file exists
        if not os.path.exists(abs_file_path):
            return f'Error: File "{file_path}" not found.'

        # 3️ Check Python file extension
        if not file_path.endswith(".py"):
            return f'Error: "{file_path}" is not a Python file.'

        # 4️ Run the file
        completed_process = subprocess.run(
            ["python3", abs_file_path] + args,
            cwd=abs_working_dir,
            capture_output=True,
            text=True,
            timeout=30
        )
        # Capture stdout and stderr
        stdout = completed_process.stdout.strip()
        stderr = completed_process.stderr.strip()

        # 5️ Build result output
        output_parts = []
        if stdout:
            output_parts.append(f"STDOUT:\n{stdout}")
        if stderr:
            output_parts.append(f"STDERR:\n{stderr}")
        if completed_process.returncode != 0:
            output_parts.append(f"Process exited with code {completed_process.returncode}")

        # If no output at all
        if not output_parts:
            return "No output produced."

        return "\n".join(output_parts)

    except Exception as e:
        return f"Error: executing Python file: {e}"
