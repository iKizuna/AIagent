import os
from google.genai import types

# Define the schema for the function
schema_write_file = types.FunctionDeclaration(
    name="write_file",
    description="Write or overwrite a file in the specified working directory. Truncates if file exceeds allowed size.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="The path to the file (relative to the working directory).",
            ),
            "content": types.Schema(
                type=types.Type.STRING,
                description="The content to write into the file.",
            ),
        },
        required=["file_path", "content"],  # ✅ required fields
    ),
)

    
def write_file(working_directory, file_path, content):
    try:
        # Step 1: Build full path and resolve absolute paths
        full_path = os.path.join(working_directory, file_path)
        abs_working_dir = os.path.abspath(working_directory)
        abs_full_path = os.path.abspath(full_path)

        # Step 2: Ensure the file is inside the working directory
        if not abs_full_path.startswith(abs_working_dir):
            return f'Error: Cannot write to "{file_path}" as it is outside the permitted working directory'
        # Step 3: Create directories if they do not exist
        os.makedirs(os.path.dirname(abs_full_path), exist_ok=True)
        # Step 4: Write content to the file
        with open(abs_full_path, "w", encoding="utf-8") as f:
            f.write(content)
        return f'Successfully wrote to "{file_path}" ({len(content)} characters written)'
    except Exception as e:
        return f"Error: {str(e)}"