import os
from config import MAX_CHARS
from google.genai import types

# Define the schema for the function
schema_get_file_content = types.FunctionDeclaration(
    name="get_file_content",
    description="Read file contents from the specified path, constrained to the working directory. If the file exceeds a certain size, it will be truncated.",
    parameters=types.Schema(
        type=types.Type.OBJECT,
        properties={
            "file_path": types.Schema(
                type=types.Type.STRING,
                description="The directory to read the file from, relative to the working directory. If not provided, uses the working directory itself.",
            ),
        },
        required=["file_path"],  # ✅ must be provided
    ),
)
    
def get_file_content(working_directory, file_path):
    try:
        # Step 1: Build full path and resolve absolute paths
        full_path = os.path.join(working_directory, file_path)
        abs_working_dir = os.path.abspath(working_directory)
        abs_full_path = os.path.abspath(full_path)

        # Step 2: Ensure the file is inside the working directory
        if not abs_full_path.startswith(abs_working_dir):
            return f'Error: Cannot read "{file_path}" as it is outside the permitted working directory'

        # Step 3: Check if it's a file
        if not os.path.isfile(abs_full_path):
            return f'Error: File not found or is not a regular file: "{file_path}"'

        # Step 4: Read and return file content
        with open(abs_full_path, "r", encoding="utf-8") as f:
            content = f.read()
        
        # Step 5: Check if content exceeds MAX_CHARS and truncate if necessary
        if len(content) > MAX_CHARS:
            truncated_content = content[:MAX_CHARS]
            return truncated_content + f' [...File "{file_path}" truncated at {MAX_CHARS} characters]'
        return content

    except Exception as e:
        return f"Error: {str(e)}"
